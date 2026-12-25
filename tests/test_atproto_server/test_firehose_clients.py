"""Clients of the SDK against servers of the SDK over a real socket."""

import asyncio
import contextlib
import inspect
import threading
import typing as t
from functools import partial
from pathlib import Path

import pytest
import typing_extensions as te
from atproto_client import models
from atproto_core.cid import CID
from atproto_crypto.did import private_key_to_did_key
from atproto_firehose import (
    AsyncFirehoseSubscribeLabelsClient,
    AsyncFirehoseSubscribeReposClient,
    FirehoseSubscribeLabelsClient,
    FirehoseSubscribeReposClient,
    parse_subscribe_labels_message,
    parse_subscribe_repos_message,
)
from atproto_repo import CreateRecord, DeleteRecord, RepoWriter, UpdateRecord, verify_commit
from atproto_server import AsyncXrpcServer, Context, XrpcServer
from atproto_server.events import AsyncEventLog, EventLog, EventStore, MemoryEventStore, SQLiteEventStore
from atproto_server.ext.websockets import start_server
from atproto_server.labels import AsyncLabeler, Labeler, MemoryLabelStore, SQLiteLabelStore, verify_label
from atproto_subscription.exceptions import SubscriptionError
from atproto_subscription.frames import MessageFrame
from atproto_subscription.websocket import AsyncWebsocketClient, WebsocketClient, WebsocketClientBase
from cryptography.hazmat.primitives.asymmetric.ec import SECP256K1, generate_private_key

from tests.test_atproto_server.helpers import AnyServer, returning

if t.TYPE_CHECKING:
    from concurrent.futures import Future

    from atproto_lexicon.method import SubscriptionModule
    from websockets.asyncio.server import Server

T = t.TypeVar('T')
AnyLog = t.Union[EventLog[t.Any], AsyncEventLog[t.Any]]
AnyClient = t.Union[
    FirehoseSubscribeLabelsClient,
    AsyncFirehoseSubscribeLabelsClient,
    FirehoseSubscribeReposClient,
    AsyncFirehoseSubscribeReposClient,
]

_Labels = models.ComAtprotoLabelSubscribeLabels.Labels
_Repos = models.ComAtprotoSyncSubscribeRepos

_TIMEOUT = 120.0
_DID = 'did:plc:abc'
_KEY = generate_private_key(SECP256K1())
_COLLECTION = 'app.bsky.feed.post'
_RKEY = '3kaaaaaaaaa22'

both_servers = pytest.mark.parametrize('is_server_async', [False, True], ids=['sync-server', 'async-server'])
both_clients = pytest.mark.parametrize('is_client_async', [False, True], ids=['sync-client', 'async-client'])


@pytest.fixture(autouse=True)
def _reconnect_quickly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(WebsocketClientBase, '_get_reconnection_delay', returning(0.05))


class _Service:
    """Server that listens on a port in its own thread."""

    def __init__(self, loop: asyncio.AbstractEventLoop, listener: 'Server') -> None:
        self._loop = loop
        self._listener = listener
        port = next(iter(listener.sockets)).getsockname()[1]
        self.url = f'ws://127.0.0.1:{port}/xrpc'

    def run(self, call: t.Callable[[], t.Union[T, t.Coroutine[t.Any, t.Any, T]]]) -> T:
        """Call a method of either kind the way an application would."""
        result = call()
        if not inspect.iscoroutine(result):
            return t.cast('T', result)

        running = t.cast('Future[T]', asyncio.run_coroutine_threadsafe(result, self._loop))
        return running.result(_TIMEOUT)

    def cut_connections(self) -> int:
        """Drop the connections without a goodbye."""

        async def cut() -> int:
            connections = list(self._listener.connections)
            for connection in connections:
                connection.transport.abort()

            return len(connections)

        return asyncio.run_coroutine_threadsafe(cut(), self._loop).result(_TIMEOUT)


@contextlib.contextmanager
def _serve(server: AnyServer) -> t.Generator[_Service, None, None]:
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    context = start_server(server, '127.0.0.1', 0)
    try:
        yield _Service(loop, asyncio.run_coroutine_threadsafe(context.__aenter__(), loop).result(_TIMEOUT))
    finally:
        asyncio.run_coroutine_threadsafe(context.__aexit__(None, None, None), loop).result(_TIMEOUT)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(_TIMEOUT)
        loop.close()


class _Consumer:
    """Client in its own thread that keeps its cursor up to date."""

    def __init__(
        self,
        client_type: t.Type[AnyClient],
        url: str,
        cursor: int,
        on_frame: t.Optional[t.Callable[[int], object]] = None,
    ) -> None:
        self.frames: t.List[MessageFrame] = []
        self.error: t.Optional[BaseException] = None
        self._create_client = partial(client_type, {'cursor': cursor}, base_uri=url)
        self._client: t.Optional[AnyClient] = None
        self._on_frame = on_frame
        self._changed = threading.Condition()
        self._loop: t.Optional[asyncio.AbstractEventLoop] = None
        self._is_async = issubclass(client_type, AsyncWebsocketClient)
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> 'te.Self':
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        if self._thread.is_alive():
            self._stop()

        self._thread.join(_TIMEOUT)
        assert not self._thread.is_alive()

    @property
    def seqs(self) -> t.List[int]:
        return [frame.body['seq'] for frame in self.frames if 'seq' in frame.body]

    def wait_for(self, count: int) -> None:
        with self._changed:
            assert self._changed.wait_for(lambda: len(self.frames) >= count, _TIMEOUT), len(self.frames)

    def join(self) -> None:
        self._thread.join(_TIMEOUT)

    def _stop(self) -> None:
        if self._loop is None:
            t.cast('WebsocketClient[MessageFrame]', self._client).stop()
            return

        stopping = t.cast('AsyncWebsocketClient[MessageFrame]', self._client).stop()
        asyncio.run_coroutine_threadsafe(stopping, self._loop).result(_TIMEOUT)

    def _run(self) -> None:
        try:
            if self._is_async:
                asyncio.run(self._run_async())
            else:
                self._client = self._create_client()
                t.cast('WebsocketClient[MessageFrame]', self._client).start(self._receive)
        except Exception as e:  # noqa: BLE001
            self.error = e

    async def _run_async(self) -> None:
        # locks of Python 3.9 belong to the event loop in which they are created
        self._client = self._create_client()
        self._loop = asyncio.get_running_loop()
        await t.cast('AsyncWebsocketClient[MessageFrame]', self._client).start(self._receive_async)

    async def _receive_async(self, frame: MessageFrame) -> None:
        self._receive(frame)

    def _receive(self, frame: MessageFrame) -> None:
        if self._client is not None and 'seq' in frame.body:
            self._client.update_params({'cursor': frame.body['seq']})

        with self._changed:
            self.frames.append(frame)
            self._changed.notify_all()

        if self._on_frame is not None:
            self._on_frame(len(self.frames))


def _get_labels_client(is_async: bool) -> t.Type[AnyClient]:
    return AsyncFirehoseSubscribeLabelsClient if is_async else FirehoseSubscribeLabelsClient


def _get_repos_client(is_async: bool) -> t.Type[AnyClient]:
    return AsyncFirehoseSubscribeReposClient if is_async else FirehoseSubscribeReposClient


def _exercise(
    service: _Service, consumer: _Consumer, publish: t.Callable[[], object], published: int, count: int = 5
) -> None:
    """Publish while the client replays, while it listens, while it is away and after it is back."""
    with consumer:
        consumer.wait_for(published)
        for _ in range(count):
            publish()
        consumer.wait_for(published + count)

        assert service.cut_connections() == 1
        for _ in range(count):
            publish()
        consumer.wait_for(published + 2 * count)

        for _ in range(count):
            publish()
        consumer.wait_for(published + 3 * count)

    assert consumer.error is None
    assert consumer.seqs == list(range(1, published + 3 * count + 1))


@both_servers
@both_clients
def test_labels(tmp_path: Path, is_server_async: bool, is_client_async: bool) -> None:
    store = SQLiteLabelStore(tmp_path / 'labels.db')
    server: AnyServer
    labeler: t.Union[Labeler, AsyncLabeler]
    if is_server_async:
        labeler = AsyncLabeler(_DID, _KEY, store)
        server = AsyncXrpcServer()
        server.include(labeler)
    else:
        labeler = Labeler(_DID, _KEY, store)
        server = XrpcServer()
        server.include(labeler)

    uris: t.List[str] = []

    with _serve(server) as service:

        def publish() -> None:
            uris.append(f'at://did:plc:alice/{_COLLECTION}/{len(uris)}')
            service.run(lambda: labeler.create(uris[-1], 'spam'))

        for _ in range(5):
            publish()

        consumer = _Consumer(_get_labels_client(is_client_async), service.url, 0)
        _exercise(service, consumer, publish, published=5)

    messages = [parse_subscribe_labels_message(frame) for frame in consumer.frames]
    received = [message.labels[0] for message in messages if isinstance(message, _Labels)]
    assert [label.uri for label in received] == uris
    assert all(verify_label(label, labeler.did_key) for label in received)


class _Repository:
    """Repository whose record is created, changed and deleted in turn."""

    def __init__(self) -> None:
        self._writer = RepoWriter(_DID, _KEY)
        self._count = 0

    def write(self) -> _Repos.Commit:
        step = self._count % 3
        record = {'$type': _COLLECTION, 'text': str(self._count), 'createdAt': '2026-01-01T00:00:00.000Z'}
        write = [
            CreateRecord(_COLLECTION, _RKEY, record),
            UpdateRecord(_COLLECTION, _RKEY, record),
            DeleteRecord(_COLLECTION, _RKEY),
        ][step]
        self._count += 1

        diff = self._writer.apply([write])
        return _Repos.Commit(
            seq=0,
            repo=_DID,
            commit=diff.cid,
            rev=diff.commit.rev,
            since=diff.since,
            prev_data=diff.prev_data,
            blocks=diff.car,
            ops=diff.ops,
            blobs=[],
            rebase=False,
            too_big=False,
            time='2026-01-01T00:00:00.000Z',
        )


def _create_server(
    module: 'SubscriptionModule[t.Any, t.Any]', store: EventStore, is_async: bool
) -> t.Tuple[AnyServer, AnyLog]:
    if is_async:
        async_log: AsyncEventLog[t.Any] = AsyncEventLog(module, store)
        async_server = AsyncXrpcServer()

        def subscribe_async(params: t.Any, ctx: Context[None]) -> t.AsyncIterator[t.Any]:
            return async_log.subscribe(params.cursor, ctx)

        async_server.add(module, subscribe_async)
        return async_server, async_log

    log: EventLog[t.Any] = EventLog(module, store)
    server = XrpcServer()

    def subscribe(params: t.Any, ctx: Context[None]) -> t.Iterator[t.Any]:
        return log.subscribe(params.cursor, ctx)

    server.add(module, subscribe)
    return server, log


@both_servers
@both_clients
def test_repos(tmp_path: Path, is_server_async: bool, is_client_async: bool) -> None:
    server, log = _create_server(_Repos, SQLiteEventStore(tmp_path / 'events.db'), is_server_async)
    repository = _Repository()
    commits: t.List[_Repos.Commit] = []

    with _serve(server) as service:

        def publish() -> None:
            commits.append(repository.write())
            service.run(lambda: log.append(commits[-1]))

        for _ in range(4):
            publish()
        service.run(lambda: log.append(_Repos.Identity(seq=0, did=_DID, time='2026-01-01T00:00:00.000Z')))

        consumer = _Consumer(_get_repos_client(is_client_async), service.url, 0)
        _exercise(service, consumer, publish, published=5)

    messages = [parse_subscribe_repos_message(frame) for frame in consumer.frames]
    assert isinstance(messages[4], _Repos.Identity)

    received = [message for message in messages if isinstance(message, _Repos.Commit)]
    assert [message.model_copy(update={'seq': 0}) for message in received] == commits
    for message in received:
        assert verify_commit(message, private_key_to_did_key(_KEY)).inductive


@both_clients
def test_commit_keeps_links_and_nulls(is_client_async: bool) -> None:
    server, log = _create_server(_Repos, MemoryEventStore(), is_async=False)
    repository = _Repository()
    with _serve(server) as service:
        for _ in range(3):
            service.run(lambda: log.append(repository.write()))
        with _Consumer(_get_repos_client(is_client_async), service.url, 0) as consumer:
            consumer.wait_for(3)

    created, _, deleted = [frame.body for frame in consumer.frames]
    assert created['since'] is None
    assert isinstance(created['commit'], CID)
    assert isinstance(created['ops'][0]['cid'], CID)
    assert deleted['ops'][0]['cid'] is None
    assert isinstance(deleted['ops'][0]['prev'], CID)
    assert isinstance(deleted['prevData'], CID)


@both_servers
@both_clients
def test_connection_lost_during_replay(is_server_async: bool, is_client_async: bool) -> None:
    count = 600
    server = _create_labels_server(count, is_server_async)

    with _serve(server) as service:
        cuts: t.List[int] = []

        def cut(received: int) -> None:
            if received in {50, 250}:
                cuts.append(service.cut_connections())

        with _Consumer(_get_labels_client(is_client_async), service.url, 0, on_frame=cut) as consumer:
            consumer.wait_for(count)

    assert len(cuts) == 2
    assert consumer.seqs == list(range(1, count + 1))


def _create_labels_server(count: int, is_async: bool, max_count: t.Optional[int] = None) -> AnyServer:
    store = MemoryEventStore(max_count=max_count)
    label = Labeler(_DID, _KEY, MemoryLabelStore()).create(_DID, 'spam')
    log = EventLog(models.ComAtprotoLabelSubscribeLabels, store)
    for _ in range(count):
        log.append(_Labels(seq=0, labels=[label]))

    server, _ = _create_server(models.ComAtprotoLabelSubscribeLabels, store, is_async)
    return server


@both_servers
@both_clients
def test_cursor_in_the_future_stops_the_client(is_server_async: bool, is_client_async: bool) -> None:
    server = _create_labels_server(3, is_server_async)
    with _serve(server) as service:
        consumer = _Consumer(_get_labels_client(is_client_async), service.url, 4)
        with consumer:
            consumer.join()

    assert isinstance(consumer.error, SubscriptionError)
    assert consumer.error.args[0].error == 'FutureCursor'


@both_servers
@both_clients
def test_outdated_cursor_is_announced(is_server_async: bool, is_client_async: bool) -> None:
    server = _create_labels_server(3, is_server_async, max_count=1)
    with _serve(server) as service, _Consumer(_get_labels_client(is_client_async), service.url, 1) as consumer:
        consumer.wait_for(2)

    info = parse_subscribe_labels_message(consumer.frames[0])
    assert isinstance(info, models.ComAtprotoLabelSubscribeLabels.Info)
    assert info.name == 'OutdatedCursor'
    assert consumer.seqs == [3]
