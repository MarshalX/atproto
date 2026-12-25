"""Runs the same scenarios against the synchronous and the asynchronous indexer, without a network."""

import asyncio
import contextlib
import os
import threading
import typing as t

import typing_extensions as te
from atproto_indexer import AsyncIndexer, Indexer
from atproto_indexer._connection import AsyncConnection, Connection, to_async_changes
from atproto_indexer._schedule import Delivery
from atproto_repo.sync import RecordEvent, RepoEvent
from websockets.exceptions import ConnectionClosed
from websockets.sync.server import Server, ServerConnection, serve

WAIT = 20.0

Handler = t.Callable[[t.Any], None]


def wait_until(condition: t.Callable[[], object]) -> None:
    waiting = threading.Event()
    for _ in range(int(WAIT / 0.01)):
        if condition():
            return

        waiting.wait(0.01)

    raise AssertionError('Nothing happened')


def alice(rkey: str, text: str = '', did: str = 'did:plc:alice', action: t.Any = 'create') -> RecordEvent:
    record = {'$type': 'app.bsky.feed.post', 'text': text or rkey, 'createdAt': '2026-12-05T00:00:00.000Z'}
    return RecordEvent(
        did=did,
        rev='3kaaaaaaaaa22',
        action=action,
        collection='app.bsky.feed.post',
        rkey=rkey,
        record=None if action == 'delete' else record,
    )


def bob(rkey: str) -> RecordEvent:
    return alice(rkey, did='did:plc:bob')


class ListSource:
    """Gives each event as its own delivery, and then nothing until the stop."""

    def __init__(self, *events: RepoEvent, on_finished: t.Callable[[], None] = lambda: None) -> None:
        self.on_finished = on_finished
        self.deliveries = [(number, [event]) for number, event in enumerate(events, start=1)]
        self.emitted: t.List[int] = []
        self.confirmed: t.List[int] = []
        self.cursors: t.List[int] = []
        self.collections: t.Collection[str] = ()
        self.is_closed = False

    def connect(self, collections: t.Collection[str]) -> Connection:
        self.collections = collections
        return _ListConnection(self)

    def connect_async(self, collections: t.Collection[str]) -> AsyncConnection:
        self.collections = collections
        return _AsyncListConnection(self)


class _ListConnection(Connection):
    def __init__(self, source: ListSource) -> None:
        self._source = source
        self._stopped = threading.Event()

    @te.override
    def receive(self, cursor: t.Optional[int], emit: t.Callable[[t.Any], None]) -> None:
        for position, events in self._source.deliveries:
            emit(Delivery(position, events[0].did, contextlib.nullcontext(events)))
            self._source.emitted.append(position)

        self._stopped.wait()

    @te.override
    def confirm(self, delivery: t.Any) -> None:
        self._source.confirmed.append(delivery.position)
        if len(self._source.confirmed) == len(self._source.deliveries):
            self._source.on_finished()

    @te.override
    def save_cursor(self, cursor: int) -> None:
        self._source.cursors.append(cursor)

    @te.override
    def stop(self) -> None:
        self._stopped.set()

    @te.override
    def close(self) -> None:
        self._source.is_closed = True


class _AsyncListConnection(AsyncConnection):
    def __init__(self, source: ListSource) -> None:
        self._source = source

    @te.override
    async def receive(self, cursor: t.Optional[int], emit: t.Callable[[t.Any], t.Awaitable[None]]) -> None:
        for position, events in self._source.deliveries:
            await emit(Delivery(position, events[0].did, to_async_changes(events)))
            self._source.emitted.append(position)

        await asyncio.Event().wait()

    @te.override
    async def confirm(self, delivery: t.Any) -> None:
        self._source.confirmed.append(delivery.position)

    @te.override
    async def save_cursor(self, cursor: int) -> None:
        self._source.cursors.append(cursor)

    @te.override
    async def stop(self) -> None:
        pass

    @te.override
    async def close(self) -> None:
        self._source.is_closed = True


class Runner:
    """An indexer of either kind that runs in its own thread. Handlers are plain functions and may block."""

    def __init__(self, is_async: bool, source: t.Any, **options: t.Any) -> None:
        options = {'retry_delay': 0.0, 'stop_timeout': WAIT, **options}
        self.is_async = is_async
        self.indexer: t.Any = AsyncIndexer(source, **options) if is_async else Indexer(source, **options)
        self.failure: t.Optional[BaseException] = None
        self._loop: t.Optional[asyncio.AbstractEventLoop] = None
        self._thread = threading.Thread(target=self._run, daemon=True)

    def adapt(self, handler: Handler) -> t.Any:
        if not self.is_async:
            return handler

        async def call(event: t.Any) -> None:
            await asyncio.to_thread(handler, event)

        return call

    def on(self, record: t.Any, handler: Handler, **options: t.Any) -> None:
        self.indexer.on(record, **options)(self.adapt(handler))

    def on_delete(self, record: t.Any, handler: Handler) -> None:
        self.indexer.on_delete(record)(self.adapt(handler))

    def _run(self) -> None:
        try:
            if self.is_async:
                asyncio.run(self._run_async())
            else:
                self.indexer.run()
        except BaseException as e:  # noqa: BLE001
            self.failure = e

    async def _run_async(self) -> None:
        self._loop = asyncio.get_running_loop()
        await self.indexer.run()

    def start(self) -> None:
        self._thread.start()
        wait_until(lambda: self.indexer._run is not None or not self._thread.is_alive())

    def request_stop(self) -> None:
        if self._loop is None:
            self.indexer.stop()
        else:
            self._loop.call_soon_threadsafe(self.indexer.stop)

    def join(self) -> None:
        """Wait for the end and raise what ended it."""
        self._thread.join(WAIT)
        assert not self._thread.is_alive()
        if self.failure is not None:
            raise self.failure

    def stop(self) -> None:
        self.request_stop()
        self.join()

    def run_until(self, condition: t.Callable[[], object]) -> None:
        self.start()
        try:
            wait_until(lambda: condition() or not self._thread.is_alive())
        finally:
            with contextlib.suppress(RuntimeError):
                self.request_stop()

        self.join()


class WebSocketServer:
    """Local server. Each connection sends the next list of messages, and then waits or closes."""

    def __init__(self, *scripts: t.Sequence[t.Union[str, bytes]], closes: bool = False) -> None:
        self.scripts = list(scripts)
        self.paths: t.List[str] = []
        self.headers: t.List[t.Any] = []
        self.received: t.List[t.Union[str, bytes]] = []
        self._closes = closes
        self._server: Server = serve(self._handle, '127.0.0.1', 0, compression=None)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def url(self) -> str:
        return f'ws://127.0.0.1:{self._server.socket.getsockname()[1]}'

    def _handle(self, connection: ServerConnection) -> None:
        request = connection.request
        assert request is not None
        self.paths.append(request.path)
        self.headers.append(request.headers)

        script = self.scripts.pop(0) if self.scripts else []
        with contextlib.suppress(ConnectionClosed):
            for message in script:
                connection.send(message)
            if self._closes and self.scripts:
                return

            for received in connection:
                self.received.append(received)

    def close(self) -> None:
        self._server.shutdown()
        self._thread.join(WAIT)
        # websockets before 17 leaves its pipe open, which does not exist on Windows
        if isinstance(getattr(self._server, 'shutdown_watcher', None), int):
            os.close(self._server.shutdown_watcher)
            os.close(self._server.shutdown_notifier)
