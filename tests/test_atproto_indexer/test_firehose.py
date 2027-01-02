import asyncio
import itertools
import threading
import typing as t

import httpx
import libipld
import pytest
import typing_extensions as te
from atproto_client import models
from atproto_firehose.exceptions import FirehoseError
from atproto_identity.resolver import AsyncIdResolver, IdResolver
from atproto_indexer import AccountEvent, AsyncIndexer, HandlerError, Indexer, IndexerError, VerifiedFirehose, _fetches
from atproto_repo import CommitDiff, CreateRecord, DeleteRecord, RepoWriter
from atproto_repo.sync import AsyncRepoTracker, MemorySyncState, RepoState, RepoTracker, SQLiteSyncState, _flows

from tests.test_atproto_repo.repo_builder import COLLECTION, DID, PRIVATE_KEY, commit_event, post
from tests.test_atproto_repo.tracker_harness import World, _AsyncDidResolver, _DidResolver, did_document

from .conftest import MakeRunner, MakeServer
from .harness import Runner, WebSocketServer, wait_until

Post = models.AppBskyFeedPost
OTHER_DID = 'did:plc:aaaaaaaaaaaaaaaaaaaaaaaa'
_TIME = '2026-12-05T00:00:00.000Z'
_ACCOUNT: t.Dict[str, t.Any] = {'time': _TIME, 'active': False, 'status': 'deactivated'}


def encode(kind: str, body: t.Dict[str, t.Any]) -> bytes:
    return libipld.encode_dag_cbor({'op': 1, 't': f'#{kind}'}) + libipld.encode_dag_cbor(body)


def encode_error(name: str) -> bytes:
    return libipld.encode_dag_cbor({'op': -1}) + libipld.encode_dag_cbor({'error': name, 'message': 'no'})


def encode_commit(seq: int, diff: CommitDiff) -> bytes:
    body = commit_event(diff, seq=seq).model_dump(by_alias=True)
    body.pop('$type')
    return encode('commit', body)


def encode_account(seq: int, did: str = DID) -> bytes:
    return encode('account', {**_ACCOUNT, 'did': did, 'seq': seq})


class Relay:
    """A repository, the events that it made, and what the tracker sees of the network."""

    def __init__(self) -> None:
        self.world = World()
        self.world.respond = lambda: httpx.Response(200, content=self.writer.export())
        self.writer = RepoWriter(DID, PRIVATE_KEY)
        self.commits: t.List[bytes] = []

    def create(self, rkey: str) -> bytes:
        diff = self.writer.apply([CreateRecord(COLLECTION, rkey, post(rkey))])
        self.commits.append(encode_commit(len(self.commits) + 1, diff))
        return self.commits[-1]

    async def _answer_async(self, request: httpx.Request) -> httpx.Response:
        return await asyncio.to_thread(self.world.answer, request)

    def make_source(
        self, runner_type: str, server: WebSocketServer, state: t.Any, on_unknown: str = 'follow', **options: t.Any
    ) -> t.Any:
        resolver: t.Any = AsyncIdResolver() if runner_type == 'async' else IdResolver()
        resolver._did = (_AsyncDidResolver if runner_type == 'async' else _DidResolver)(self.world)
        tracker_type: t.Any = AsyncRepoTracker if runner_type == 'async' else RepoTracker
        transport = httpx.MockTransport(self._answer_async if runner_type == 'async' else self.world.answer)
        tracker = tracker_type(state, resolver, transport=transport, on_unknown=on_unknown)
        return VerifiedFirehose(tracker=tracker, base_uri=server.url, **options)


@pytest.fixture
def relay() -> Relay:
    return Relay()


class Scenario:
    def __init__(self, kind: str, relay: Relay) -> None:
        self.relay = relay
        self.seen: t.List[t.Tuple[str, bool]] = []
        self.state: t.Any = MemorySyncState()
        self._kind = kind

    def make_runner(
        self, server: WebSocketServer, handler: t.Optional[t.Callable[[t.Any], None]] = None, **options: t.Any
    ) -> Runner:
        source = self.relay.make_source(self._kind, server, self.state, **options)
        runner = Runner(self._kind == 'async', source, max_retries=0)
        runner.on(Post, handler or self.handle)
        return runner

    def handle(self, event: t.Any) -> None:
        self.seen.append((event.rkey, event.live))

    @property
    def rkeys(self) -> t.List[str]:
        return [rkey for rkey, _ in self.seen]


@pytest.fixture(params=['sync', 'async'])
def scenario(request: pytest.FixtureRequest, relay: Relay) -> Scenario:
    return Scenario(request.param, relay)


def add_account(world: World, number: int) -> RepoWriter:
    did = f'did:web:account{number}.example.com'
    world.documents[did] = did_document(did, pds=f'https://pds{number}.example.com')
    return RepoWriter(did, PRIVATE_KEY)


def get_cursor(state: t.Any, server: WebSocketServer) -> t.Optional[int]:
    cursor: t.Optional[int] = state.get_cursor(f'firehose:{server.url}')
    return cursor


def test_verified_events_are_handled_and_the_cursor_is_stored(scenario: Scenario, make_server: MakeServer) -> None:
    relay = scenario.relay
    server = make_server([relay.create('a'), relay.create('b')], [relay.create('c')])
    runner = scenario.make_runner(server)
    runner.run_until(lambda: len(scenario.seen) == 2)

    assert scenario.seen == [('a', True), ('b', True)]
    assert get_cursor(scenario.state, server) == 2
    assert server.paths == ['/com.atproto.sync.subscribeRepos']

    scenario.make_runner(server).run_until(lambda: len(scenario.seen) == 3)
    assert server.paths[1] == '/com.atproto.sync.subscribeRepos?cursor=2'
    assert get_cursor(scenario.state, server) == 3


def test_start_is_used_only_without_a_stored_cursor(scenario: Scenario, make_server: MakeServer) -> None:
    server = make_server([scenario.relay.create('a')], [])
    scenario.make_runner(server, start=0).run_until(lambda: scenario.seen)
    scenario.make_runner(server, start=0).run_until(lambda: len(server.paths) == 2)

    assert [path.partition('?')[2] for path in server.paths] == ['cursor=0', 'cursor=1']


def test_a_reconnect_continues_and_repeated_events_are_handled_once(
    scenario: Scenario, make_server: MakeServer
) -> None:
    first, second, third = (scenario.relay.create(rkey) for rkey in 'abc')
    server = make_server([first, second], [first, second, third], closes=True)
    scenario.make_runner(server).run_until(lambda: len(scenario.seen) == 3)

    assert scenario.rkeys == ['a', 'b', 'c']
    assert server.paths[1].endswith('?cursor=2')
    assert get_cursor(scenario.state, server) == 3


def test_a_slow_consumer_reconnects_and_a_wrong_cursor_is_fatal(scenario: Scenario, make_server: MakeServer) -> None:
    server = make_server([scenario.relay.create('a'), encode_error('ConsumerTooSlow')], [encode_error('FutureCursor')])
    with pytest.raises(FirehoseError, match='FutureCursor'):
        scenario.make_runner(server).run_until(lambda: False)

    assert len(server.paths) == 2
    assert scenario.rkeys == ['a']
    assert get_cursor(scenario.state, server) == 1


def test_only_chosen_accounts_are_tracked_but_the_cursor_moves(scenario: Scenario, make_server: MakeServer) -> None:
    server = make_server(
        [
            scenario.relay.create('a'),
            encode('account', {**_ACCOUNT, 'did': OTHER_DID, 'repo': DID, 'seq': 2}),
            encode('commit', {'repo': OTHER_DID, 'seq': 3}),
            encode('commit', {'repo': DID, 'seq': 4}),
            encode('unheard', {'did': DID, 'seq': 5}),
            encode('info', {'name': 'OutdatedCursor'}),
            encode_account(6),
        ]
    )
    accounts: t.List[t.Any] = []
    runner = scenario.make_runner(server, dids={DID})
    runner.indexer.on_account(runner.adapt(accounts.append))
    runner.run_until(lambda: accounts)

    assert accounts == [AccountEvent(DID, active=False, status='deactivated')]
    assert get_cursor(scenario.state, server) == 6


def test_a_gap_is_filled_from_the_host(scenario: Scenario, make_server: MakeServer) -> None:
    first, _, third = (scenario.relay.create(rkey) for rkey in 'abc')
    server = make_server([first, third])
    scenario.make_runner(server).run_until(lambda: len(scenario.seen) == 3)

    assert scenario.seen == [('a', True), ('b', False), ('c', False)]
    assert scenario.state.get(DID).synchronized


@pytest.mark.parametrize('blocks', [b'', b'garbage', b'\x01\x01'], ids=['empty', 'garbage', 'header not a map'])
def test_a_damaged_commit_is_rejected_and_its_repository_fetched(
    scenario: Scenario, make_server: MakeServer, blocks: bytes
) -> None:
    first = scenario.relay.create('a')
    diff = scenario.relay.writer.apply([CreateRecord(COLLECTION, 'b', post('b'))])
    body = commit_event(diff, seq=2, blocks=blocks).model_dump(by_alias=True)
    body.pop('$type')
    server = make_server([first, encode('commit', body), encode_account(3, OTHER_DID)])
    runner = scenario.make_runner(server)
    runner.run_until(lambda: len(scenario.seen) == 2 and get_cursor(scenario.state, server) == 3)

    assert scenario.seen == [('a', True), ('b', False)]
    assert scenario.state.get(DID).synchronized


def test_a_failure_during_the_recovery_stops_the_indexer_and_repeats_it(
    scenario: Scenario, make_server: MakeServer
) -> None:
    first, _, third = (scenario.relay.create(rkey) for rkey in 'abc')
    server = make_server([first, third], [])

    def fail(event: t.Any) -> None:
        if not event.live:
            raise ValueError

    with pytest.raises(HandlerError):
        scenario.make_runner(server, fail).run_until(lambda: False)

    assert not scenario.state.get(DID).synchronized
    scenario.make_runner(server).run_until(lambda: len(scenario.seen) == 2)
    assert scenario.seen == [('b', False), ('c', False)]


class _Crash(Exception):
    pass


class _CrashingState(MemorySyncState):
    """Fails at one of the two writes until it is repaired."""

    def __init__(self, method: str) -> None:
        super().__init__()
        self.crashing = method

    def _crash(self, method: str) -> None:
        if self.crashing == method:
            raise _Crash

    @te.override
    def save(self, state: t.Any, records: t.Any) -> None:
        self._crash('save')
        super().save(state, records)

    @te.override
    def set_cursor(self, source: str, cursor: int) -> None:
        self._crash('set_cursor')
        super().set_cursor(source, cursor)


@pytest.mark.parametrize(
    ('method', 'expected'),
    [('save', ['a', 'a', 'b']), ('set_cursor', ['a', 'b'])],
    ids=['after the handler', 'before the cursor'],
)
def test_nothing_is_lost_in_a_crash(
    scenario: Scenario, make_server: MakeServer, method: str, expected: t.List[str]
) -> None:
    first, second = scenario.relay.create('a'), scenario.relay.create('b')
    scenario.state = _CrashingState(method)
    server = make_server([first], [first, second])

    with pytest.raises(_Crash):
        scenario.make_runner(server).run_until(lambda: False)

    assert get_cursor(scenario.state, server) in (None, 0)
    scenario.state.crashing = ''
    scenario.make_runner(server).run_until(lambda: get_cursor(scenario.state, server) == 2)

    assert scenario.rkeys == expected


def test_the_first_event_comes_again_if_it_was_not_handled(scenario: Scenario, make_server: MakeServer) -> None:
    scenario.relay.create('earlier')
    server = make_server([scenario.relay.create('a')], [])

    def fail(_: t.Any) -> None:
        raise ValueError

    with pytest.raises(HandlerError):
        scenario.make_runner(server, fail).run_until(lambda: False)

    scenario.make_runner(server).run_until(lambda: len(server.paths) == 2)
    assert server.paths[1].endswith('?cursor=1')


def test_a_poison_record_comes_again_after_a_restart(scenario: Scenario, make_server: MakeServer) -> None:
    first, second = scenario.relay.create('a'), scenario.relay.create('b')
    server = make_server([first, second], [second])

    def fail(event: t.Any) -> None:
        scenario.handle(event)
        if event.rkey == 'b':
            raise ValueError

    with pytest.raises(HandlerError):
        scenario.make_runner(server, fail).run_until(lambda: False)

    assert get_cursor(scenario.state, server) == 1
    scenario.make_runner(server).run_until(lambda: len(scenario.seen) == 3)
    assert scenario.rkeys == ['a', 'b', 'b']


def test_a_stop_does_not_wait_for_a_download(
    scenario: Scenario, make_server: MakeServer, release: threading.Event
) -> None:
    downloading = threading.Event()

    def respond() -> httpx.Response:
        downloading.set()
        release.wait()
        return httpx.Response(503)

    scenario.relay.world.respond = respond
    first, _, third = (scenario.relay.create(rkey) for rkey in 'abc')
    server = make_server([first, third])
    runner = scenario.make_runner(server)
    runner.start()
    assert downloading.wait()
    try:
        runner.request_stop()
        wait_until(lambda: get_cursor(scenario.state, server) == 3)
    finally:
        release.set()
        runner.join()

    assert scenario.rkeys == ['a']


def test_keys_do_not_wait_for_downloads(
    scenario: Scenario, make_server: MakeServer, monkeypatch: pytest.MonkeyPatch, release: threading.Event
) -> None:
    monkeypatch.setattr(_flows, '_FIRST_RETRY_DELAY', 0.01)
    world = scenario.relay.world

    def respond() -> httpx.Response:
        release.wait()
        return httpx.Response(503)

    world.respond = respond
    seq = itertools.count(1)
    messages: t.List[bytes] = []
    for number in range(8):
        writer = add_account(world, number)
        first, _, third = (writer.apply([CreateRecord(COLLECTION, rkey, post(rkey))]) for rkey in 'abc')
        messages += [encode_commit(next(seq), first), encode_commit(next(seq), third)]

    def count_waiting() -> t.Dict[str, int]:
        counts: t.Dict[str, int] = scenario.state.count_waiting()
        return counts

    waiting = 200
    for number in range(8, 8 + waiting):
        diff = add_account(world, number).apply([CreateRecord(COLLECTION, 'late', post('late'))])
        world.unavailable.add(diff.commit.did)
        messages.append(encode_commit(next(seq), diff))

    runner = scenario.make_runner(make_server(messages))
    runner.start()
    try:
        wait_until(lambda: count_waiting() == {'gap': 8, 'key': waiting} and world.requests)
        world.unavailable.clear()
        wait_until(lambda: count_waiting() == {'gap': 8})
        assert scenario.rkeys.count('late') == waiting
    finally:
        release.set()
        runner.stop()


def test_what_is_downloaded_after_a_stop_is_dropped(
    scenario: Scenario, make_server: MakeServer, release: threading.Event
) -> None:
    downloading = threading.Event()
    first, _, third = (scenario.relay.create(rkey) for rkey in 'abc')

    def respond() -> httpx.Response:
        downloading.set()
        release.wait()
        return httpx.Response(200, content=scenario.relay.writer.export())

    scenario.relay.world.respond = respond
    runner = scenario.make_runner(make_server([first, third]))
    runner.start()
    assert downloading.wait()
    downloads = [thread for thread in threading.enumerate() if thread.name.startswith('indexer-download')]
    runner.request_stop()
    if not runner.is_async:
        runner.join()

    release.set()
    runner.join()
    for thread in downloads:
        thread.join()
        assert not thread.is_alive()

    assert scenario.rkeys == ['a']
    assert not scenario.state.get(DID).synchronized


def test_a_stop_waits_for_the_handler_of_a_fetched_record(
    scenario: Scenario, make_server: MakeServer, release: threading.Event
) -> None:
    started = threading.Event()
    first = scenario.relay.create('a')
    scenario.relay.writer.apply([DeleteRecord(COLLECTION, 'a')])
    scenario.relay.create('b')
    third = scenario.relay.create('b2')
    scenario.relay.writer.apply([DeleteRecord(COLLECTION, 'b2')])

    def handle(event: t.Any) -> None:
        if not event.live:
            started.set()
            assert release.wait()

        scenario.handle(event)

    runner = scenario.make_runner(make_server([first, third]), handle)
    runner.start()
    assert started.wait()
    runner.request_stop()
    wait_until(runner.indexer._run._stopping.is_set)
    runner._thread.join(0.3)
    assert runner._thread.is_alive()

    release.set()
    runner.join()
    assert scenario.seen == [('a', True), ('b', False)]
    assert scenario.state.get(DID).synchronized


def test_only_chosen_accounts_are_fetched(scenario: Scenario, make_server: MakeServer) -> None:
    for number in range(20):
        scenario.state.save(RepoState(f'did:web:left{number}.example.com', synchronized=False, reason='gap'), {})

    scenario.relay.create('a')
    scenario.state.save(RepoState(DID, synchronized=False, reason='gap', retry_at=1.0), {})
    scenario.make_runner(make_server([]), dids={DID}).run_until(lambda: scenario.seen)

    assert scenario.rkeys == ['a']
    assert set(scenario.relay.world.lookups) == {DID}


def test_chosen_accounts_are_backfilled_before_their_first_event(
    scenario: Scenario, make_server: MakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_fetches, '_SEED_INTERVAL', 0.05)
    scenario.relay.create('a')
    late = add_account(scenario.relay.world, 1)
    dids = {DID}
    runner = scenario.make_runner(make_server([]), dids=dids, on_unknown='backfill')
    runner.start()
    wait_until(lambda: scenario.seen == [('a', False)])

    late.apply([CreateRecord(COLLECTION, 'late', post('late'))])
    scenario.relay.world.respond = lambda: httpx.Response(200, content=late.export())
    dids.add('did:web:account1.example.com')
    wait_until(lambda: len(scenario.seen) == 2)
    runner.stop()

    assert scenario.rkeys == ['a', 'late']


def test_accounts_are_not_fetched_first_without_backfill(scenario: Scenario, make_server: MakeServer) -> None:
    server = make_server([encode_account(1, OTHER_DID)])
    scenario.make_runner(server, dids={DID}).run_until(lambda: get_cursor(scenario.state, server) == 1)

    assert scenario.state.get(DID) is None


@pytest.mark.parametrize('error', [_Crash, asyncio.CancelledError])
def test_no_fetching_worker_dies_unnoticed(
    scenario: Scenario, make_server: MakeServer, error: t.Type[BaseException], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: t.Any) -> None:
        raise error

    monkeypatch.setattr(scenario.state, 'get_due', fail)
    with pytest.raises((_Crash, IndexerError)):
        scenario.make_runner(make_server([])).run_until(lambda: False)


def test_the_state_may_be_in_a_file(make_runner: MakeRunner, make_server: MakeServer, tmp_path: t.Any) -> None:
    server = make_server([encode_account(7)])
    state = SQLiteSyncState(tmp_path / 'sync.db')
    runner = make_runner(VerifiedFirehose(state, base_uri=server.url))
    seen: t.List[t.Any] = []
    runner.indexer.on_account(runner.adapt(seen.append))
    runner.run_until(lambda: seen)

    wait_until(lambda: get_cursor(state, server) == 7)
    state.close()


def test_wrong_settings_are_refused() -> None:
    with pytest.raises(ValueError, match='to the tracker'):
        VerifiedFirehose(MemorySyncState(), tracker=RepoTracker())
    with pytest.raises(TypeError, match='container'):
        VerifiedFirehose(dids=DID)
    with pytest.raises(TypeError, match='needs a RepoTracker'):
        Indexer(VerifiedFirehose(tracker=AsyncRepoTracker())).run()
    with pytest.raises(TypeError, match='needs an AsyncRepoTracker'):
        asyncio.run(AsyncIndexer(VerifiedFirehose(tracker=RepoTracker())).run())
