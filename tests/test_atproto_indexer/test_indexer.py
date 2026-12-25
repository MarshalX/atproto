import asyncio
import threading
import typing as t

import pytest
import typing_extensions as te
from atproto_client import models
from atproto_core._effects import run_flow
from atproto_indexer import (
    AccountEvent,
    AsyncIndexer,
    DeleteEvent,
    HandlerError,
    IdentityEvent,
    Indexer,
    IndexerError,
    InvalidRecord,
    RecordEvent,
    _run,
    firehose,
    jetstream,
    tap,
)
from atproto_indexer._connection import ReconnectingMixin, StopSignal
from atproto_lexicon.exceptions import LexiconNotFoundError
from atproto_lexicon.parser import lexicon_parse_file
from atproto_lexicon.validator import LexiconValidator
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from . import harness
from .conftest import MakeRunner
from .harness import WAIT, ListSource, alice, bob, wait_until

if t.TYPE_CHECKING:
    from atproto_repo.sync import RepoEvent

Post = models.AppBskyFeedPost


def test_events_reach_their_handlers_with_their_types(make_runner: MakeRunner) -> None:
    identity = IdentityEvent('did:plc:alice', 'alice.test')
    account = AccountEvent('did:plc:alice', active=False, status='deleted')
    source = ListSource(
        alice('a', 'hi'), alice('a', 'ho', action='update'), alice('a', action='delete'), identity, account
    )
    runner = make_runner(source)
    seen: t.List[t.Any] = []
    runner.on(Post, seen.append)
    runner.on_delete(Post, seen.append)
    runner.indexer.on_identity(runner.adapt(seen.append))
    runner.indexer.on_account(runner.adapt(seen.append))

    runner.run_until(lambda: len(source.confirmed) == 5)

    created, updated, deleted = seen[:3]
    assert [type(event) for event in seen[:3]] == [RecordEvent, RecordEvent, DeleteEvent]
    assert isinstance(created.record, Post.Record)
    assert (created.action, created.record.text, created.live) == ('create', 'hi', True)
    assert created.uri == 'at://did:plc:alice/app.bsky.feed.post/a'
    assert (updated.action, updated.record.text) == ('update', 'ho')
    assert deleted.uri == created.uri
    assert seen[3:] == [identity, account]
    assert source.collections == {'app.bsky.feed.post'}
    assert source.cursors[-1] == 5
    assert source.is_closed
    assert runner.indexer.stats.handled == 5


def test_handlers_choose_actions(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'), alice('a', action='update'), alice('a', action='delete'))
    runner = make_runner(source)
    seen: t.List[t.Any] = []
    runner.on(Post, seen.append, actions=('update',))

    runner.run_until(lambda: len(source.confirmed) == 3)

    assert [event.action for event in seen] == ['update']


def test_all_handlers_of_a_record_are_called_in_order(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'))
    runner = make_runner(source)
    seen: t.List[int] = []
    runner.on(Post, lambda _: seen.append(1))
    runner.on(Post, lambda _: seen.append(2))

    runner.run_until(lambda: source.confirmed)

    assert seen == [1, 2]


def _broken(event: t.Any, **changes: t.Any) -> t.Any:
    record = {**event.record, **changes}
    event.record.clear()
    event.record.update({key: value for key, value in record.items() if value is not None})
    return event


@pytest.mark.parametrize(
    'changes',
    [
        {'createdAt': 'yesterday'},
        {'text': 'e' * 301},
        {'text': None},
        {'$type': 'app.bsky.feed.like'},
        {'$type': None},
    ],
    ids=['datetime', 'graphemes', 'missing', 'type', 'no type'],
)
def test_invalid_records_go_to_their_own_handler(make_runner: MakeRunner, changes: t.Dict[str, t.Any]) -> None:
    broken = _broken(alice('a'), **changes)
    record = broken.record
    source = ListSource(broken, alice('b'))
    runner = make_runner(source)
    seen: t.List[t.Any] = []
    invalid: t.List[t.Any] = []
    runner.on(Post, seen.append)
    runner.indexer.on_invalid(runner.adapt(invalid.append))

    runner.run_until(lambda: len(source.confirmed) == 2)

    assert [event.rkey for event in seen] == ['b']
    (event,) = invalid
    assert isinstance(event, InvalidRecord)
    assert event.uri == 'at://did:plc:alice/app.bsky.feed.post/a'
    assert event.record == record
    assert runner.indexer.stats.invalid == 1


def test_invalid_records_without_a_handler_are_counted(make_runner: MakeRunner) -> None:
    source = ListSource(_broken(alice('a'), text=None))
    runner = make_runner(source)
    runner.on(Post, pytest.fail)

    runner.run_until(lambda: source.confirmed)

    assert runner.indexer.stats.invalid == 1
    assert source.cursors[-1] == 1


def _note(**fields: t.Any) -> t.Any:
    event = alice('a')
    record = {'$type': 'com.example.note', **fields}
    return type(event)(event.did, event.rev, 'create', 'com.example.note', 'a', record=record)


@pytest.fixture
def validator(tmp_path: t.Any) -> LexiconValidator:
    path = tmp_path / 'note.json'
    path.write_text(
        '{"lexicon": 1, "id": "com.example.note", "defs": {"main": {"type": "record", "key": "any", "record": {'
        '"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}}}}}'
    )
    document = lexicon_parse_file(path)
    assert document is not None
    return LexiconValidator([document])


def test_records_without_a_model_are_checked_by_the_validator(
    make_runner: MakeRunner, validator: LexiconValidator
) -> None:
    source = ListSource(_note(text='hi'), _note(text=1))
    runner = make_runner(source, validator=validator)
    seen: t.List[t.Any] = []
    invalid: t.List[t.Any] = []
    runner.on('com.example.note', seen.append)
    runner.indexer.on_invalid(runner.adapt(invalid.append))

    runner.run_until(lambda: len(source.confirmed) == 2)

    assert [event.record for event in seen] == [{'$type': 'com.example.note', 'text': 'hi'}]
    assert [event.record['text'] for event in invalid] == [1]


def test_records_without_a_model_and_a_validator_are_not_checked(make_runner: MakeRunner) -> None:
    source = ListSource(_note(text=1))
    runner = make_runner(source)
    seen: t.List[t.Any] = []
    runner.on('com.example.note', seen.append)

    runner.run_until(lambda: source.confirmed)

    assert seen[0].record['text'] == 1


def test_a_lexicon_that_is_not_available_does_not_make_records_invalid(make_runner: MakeRunner) -> None:
    class Catalog:
        def __init__(self) -> None:
            self.statuses = ['unknown', 'valid']

        def validate_record(self, record: object, *, rkey: str) -> str:
            assert rkey == 'a'
            return self.statuses.pop(0)

    source = ListSource(_note(text='hi'))
    runner = make_runner(source, validator=Catalog(), max_retries=1)
    seen: t.List[t.Any] = []
    runner.on('com.example.note', seen.append)
    runner.run_until(lambda: source.confirmed)
    assert len(seen) == 1

    source = ListSource(_note(text='hi'))
    runner = make_runner(source, validator=Catalog(), max_retries=0)
    runner.on('com.example.note', pytest.fail)
    with pytest.raises(HandlerError) as error:
        runner.run_until(lambda: False)

    assert isinstance(error.value.__cause__, LexiconNotFoundError)


@pytest.fixture
def saves(monkeypatch: pytest.MonkeyPatch) -> t.List[t.Optional[int]]:
    """Cursors at each moment when they would be written, which comes often."""
    cursors: t.List[t.Optional[int]] = []

    class NotedSchedule(_run.Schedule[t.Any]):
        @property
        @te.override
        def cursor(self) -> t.Optional[int]:
            cursors.append(super().cursor)
            return cursors[-1]

    monkeypatch.setattr(_run, 'Schedule', NotedSchedule)
    monkeypatch.setattr(_run, '_SAVE_INTERVAL', 0.01)
    monkeypatch.setattr(_run, '_POLL_INTERVAL', 0.01)
    return cursors


def test_order_is_kept_for_each_account_and_others_do_not_wait(
    make_runner: MakeRunner, saves: t.List[t.Optional[int]]
) -> None:
    source = ListSource(alice('a1'), alice('a2'), bob('b1'), bob('b2'))
    runner = make_runner(source, concurrency=2)
    release = threading.Event()
    seen: t.List[str] = []

    def handle(event: t.Any) -> None:
        if event.rkey == 'a1':
            assert release.wait(20)

        seen.append(event.rkey)

    runner.on(Post, handle)
    runner.start()
    wait_until(lambda: seen == ['b1', 'b2'])
    done = len(saves)
    wait_until(lambda: len(saves) >= done + 3)
    assert source.cursors == [0]

    release.set()
    wait_until(lambda: len(source.confirmed) == 4)
    runner.stop()

    assert seen == ['b1', 'b2', 'a1', 'a2']
    assert source.cursors[-1] == 4


def test_a_slow_handler_stops_the_reading(make_runner: MakeRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    pending: t.List[int] = []
    add = _run.Schedule.add

    def note_pending(schedule: t.Any, delivery: t.Any) -> None:
        add(schedule, delivery)
        pending.append(schedule._pending)

    monkeypatch.setattr(_run.Schedule, 'add', note_pending)
    source = ListSource(*(alice(str(number)) for number in range(10)))
    runner = make_runner(source, max_pending=3)
    release = threading.Event()

    def wait(_: t.Any) -> None:
        release.wait(20)

    runner.on(Post, wait)
    runner.start()
    wait_until(lambda: len(source.emitted) == 3)
    assert not runner.indexer._run._schedule.has_room

    release.set()
    wait_until(lambda: len(source.confirmed) == 10)
    runner.stop()
    assert max(pending) == 3


def test_a_failed_handler_is_retried_without_the_others(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'))
    runner = make_runner(source)
    calls: t.List[str] = []

    def fail_twice(_: t.Any) -> None:
        calls.append('second')
        if calls.count('second') < 3:
            raise ValueError

    runner.on(Post, lambda _: calls.append('first'))
    runner.on(Post, fail_twice)
    runner.run_until(lambda: source.confirmed)

    assert calls == ['first', 'second', 'second', 'second']
    assert runner.indexer.stats.retried == 2


def test_a_poison_event_stops_the_indexer_before_it(make_runner: MakeRunner) -> None:
    source = ListSource(bob('b1'), alice('poison'), bob('b2'), alice('a2'))
    runner = make_runner(source, max_retries=2)
    calls: t.List[str] = []

    def handle(event: t.Any) -> None:
        calls.append(event.rkey)
        if event.rkey == 'poison':
            wait_until(lambda: 'b2' in calls)
            raise ValueError('no')

    runner.on(Post, handle)
    with pytest.raises(HandlerError, match=r'plc:alice/app[.]bsky[.]feed[.]post/poison') as error:
        runner.run_until(lambda: False)

    assert isinstance(error.value.__cause__, ValueError)
    assert calls.count('poison') == 3
    assert 'a2' not in calls
    assert source.cursors[-1] == 1
    assert 2 not in source.confirmed
    assert source.is_closed


@pytest.fixture(params=[(False, SystemExit), (True, SystemExit), (True, asyncio.CancelledError)])
def exiting(request: pytest.FixtureRequest) -> t.Tuple[t.Any, t.Type[BaseException]]:
    is_async, error = request.param
    return AsyncIndexer if is_async else Indexer, error


def _run_exiting(indexer: t.Any, error: t.Type[BaseException], calls: t.List[str], stop_at: str = '') -> None:
    def handle(event: t.Any) -> None:
        calls.append(event.rkey)
        if event.rkey == 'x':
            raise error
        if event.rkey == stop_at:
            indexer.stop()

    async def handle_async(event: t.Any) -> None:
        handle(event)

    if isinstance(indexer, Indexer):
        indexer.on(Post)(handle)
        indexer.run()
    else:
        indexer.on(Post)(handle_async)
        asyncio.run(asyncio.wait_for(indexer.run(), WAIT))


def test_a_handler_that_exits_has_failed(exiting: t.Tuple[t.Any, t.Type[BaseException]]) -> None:
    indexer_type, error = exiting
    calls: t.List[str] = []
    source = ListSource(alice('x'), alice('y'))
    with pytest.raises(HandlerError) as failure:
        _run_exiting(indexer_type(source, max_retries=1, retry_delay=0), error, calls)

    assert isinstance(failure.value.__cause__, error)
    assert calls == ['x', 'x']
    assert source.cursors == [0]

    calls.clear()
    source = ListSource(alice('x'), alice('y'))
    indexer = indexer_type(source, max_retries=0, on_failure='skip', concurrency=1)
    _run_exiting(indexer, error, calls, stop_at='y')
    assert calls == ['x', 'y']
    assert source.cursors[-1] == 2


class _Fatal(BaseException):
    pass


@pytest.mark.parametrize('error', [_Fatal, SystemExit, asyncio.CancelledError])
@pytest.mark.parametrize('is_async', [False, True])
def test_no_worker_dies_unnoticed(is_async: bool, error: t.Type[BaseException]) -> None:
    class Broken(ListSource):
        @property
        @te.override
        def confirmed(self) -> t.Any:
            raise error

        @confirmed.setter
        def confirmed(self, _: t.Any) -> None: ...

    source = Broken(alice('a'))
    expected = IndexerError if error is asyncio.CancelledError else error
    if not is_async:
        with pytest.raises(expected):
            Indexer(source).run()
    else:
        with pytest.raises(expected):
            asyncio.run(asyncio.wait_for(AsyncIndexer(source).run(), WAIT))

    assert source.cursors == [0]


def test_a_source_that_ends_is_a_failure(make_runner: MakeRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    def receive(*_: t.Any) -> None: ...

    async def receive_async(*_: t.Any) -> None: ...

    monkeypatch.setattr(harness._ListConnection, 'receive', receive)
    monkeypatch.setattr(harness._AsyncListConnection, 'receive', receive_async)
    with pytest.raises(IndexerError, match='ended by itself'):
        make_runner(ListSource()).run_until(lambda: False)


def test_retries_wait_longer_and_longer() -> None:
    waits: t.List[float] = []

    def fail(_: t.Any) -> None:
        raise ValueError

    indexer = Indexer(ListSource(), retry_delay=1.5)
    indexer.on(Post)(fail)
    with pytest.raises(HandlerError):
        run_flow(indexer._dispatcher.handle_flow([alice('a')], StopSignal(lambda: False, waits.append)))

    assert waits == [1.5, 3.0, 6.0]


def test_a_poison_event_can_be_skipped(make_runner: MakeRunner, caplog: pytest.LogCaptureFixture) -> None:
    source = ListSource(alice('poison'), alice('a2'))
    runner = make_runner(source, max_retries=1, on_failure='skip')
    seen: t.List[str] = []

    def handle(event: t.Any) -> None:
        if event.rkey == 'poison':
            raise ValueError

        seen.append(event.rkey)

    runner.on(Post, handle)
    runner.run_until(lambda: len(source.confirmed) == 2)

    assert seen == ['a2']
    assert runner.indexer.stats.skipped == 1
    assert 'Skipped RecordEvent of at://did:plc:alice/app.bsky.feed.post/poison' in caplog.text


def test_a_stop_waits_for_running_handlers_and_starts_no_others(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a1'), alice('a2'))
    runner = make_runner(source)
    started = threading.Event()
    release = threading.Event()
    seen: t.List[str] = []

    def handle(event: t.Any) -> None:
        started.set()
        assert release.wait(20)
        seen.append(event.rkey)

    runner.on(Post, handle)
    runner.start()
    assert started.wait(20)
    runner.request_stop()
    wait_until(runner.indexer._run._stopping.is_set)
    release.set()
    runner.join()

    assert seen == ['a1']
    assert source.confirmed == [1]
    assert source.cursors[-1] == 1


def test_a_stop_is_between_the_events_of_one_delivery(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'))
    events: t.List[RepoEvent] = [alice(str(number)) for number in range(1000)]
    source.deliveries[0] = (1, events)
    runner = make_runner(source)
    started = threading.Event()
    release = threading.Event()
    seen: t.List[str] = []

    def handle(event: t.Any) -> None:
        seen.append(event.rkey)
        started.set()
        assert release.wait(20)

    runner.on(Post, handle)
    runner.start()
    assert started.wait(20)
    runner.request_stop()
    wait_until(runner.indexer._run._stopping.is_set)
    release.set()
    runner.join()

    assert seen == ['0']
    assert source.confirmed == []


@pytest.mark.parametrize('indexer_type', [Indexer, AsyncIndexer])
def test_a_stop_before_the_run_counts_once(indexer_type: t.Any) -> None:
    async def run_async(indexer: t.Any) -> None:
        await asyncio.wait_for(indexer.run(), WAIT)

    def run(indexer: t.Any) -> None:
        indexer.run() if indexer_type is Indexer else asyncio.run(run_async(indexer))

    source = ListSource(alice('a'))
    calls: t.List[str] = []
    indexer = indexer_type(source)
    indexer.stop()
    run(indexer)
    assert source.emitted == []

    _run_exiting(indexer, ValueError, calls, stop_at='a')
    assert calls == ['a']


def test_a_stop_does_not_wait_for_a_retry(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'))
    runner = make_runner(source, retry_delay=1000)
    failed = threading.Event()

    def handle(_: t.Any) -> None:
        failed.set()
        raise ValueError

    runner.on(Post, handle)
    runner.start()
    assert failed.wait(20)
    runner.stop()

    assert source.confirmed == []
    assert source.cursors == [0]


def test_a_stop_gives_up_on_a_stuck_handler(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'))
    runner = make_runner(source, stop_timeout=0.1)
    started = threading.Event()
    release = threading.Event()

    def handle(_: t.Any) -> None:
        started.set()
        release.wait(20)

    runner.on(Post, handle)
    runner.start()
    assert started.wait(20)
    runner.request_stop()
    wait_until(lambda: source.is_closed)
    release.set()
    runner.join()

    assert source.cursors == [0]


def test_the_indexer_can_run_again_but_not_twice(make_runner: MakeRunner) -> None:
    source = ListSource(alice('a'))
    runner = make_runner(source)
    runner.on(Post, lambda _: None)
    runner.start()

    with pytest.raises(IndexerError, match='runs already'):
        asyncio.run(runner.indexer.run()) if runner.is_async else runner.indexer.run()

    runner.stop()
    again = make_runner(source)
    again.indexer = runner.indexer
    again.run_until(lambda: len(source.confirmed) == 2)


def test_a_failed_cursor_write_stops_the_indexer(make_runner: MakeRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    class FullDisk(t.List[int]):
        @te.override
        def append(self, _: int) -> None:
            raise OSError('disk is full')

    source = ListSource(alice('a'))
    source.cursors = FullDisk()
    runner = make_runner(source)
    runner.on(Post, lambda _: None)

    with pytest.raises(OSError, match='disk is full'):
        runner.run_until(lambda: False)

    assert source.is_closed


def test_a_failed_cursor_write_does_not_hide_the_failed_handler(
    make_runner: MakeRunner, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    class FullDisk(t.List[int]):
        @te.override
        def append(self, _: int) -> None:
            raise OSError('disk is full')

    monkeypatch.setattr(_run, '_SAVE_INTERVAL', 1000)
    source = ListSource(alice('a'), bob('poison'))
    source.cursors = FullDisk()
    runner = make_runner(source, max_retries=0)

    def handle(event: t.Any) -> None:
        if event.rkey == 'poison':
            wait_until(lambda: source.confirmed == [1])
            raise ValueError

    runner.on(Post, handle)
    with pytest.raises(HandlerError):
        runner.run_until(lambda: False)

    assert 'disk is full' in caplog.text
    assert source.is_closed


def test_a_cancelled_run_cancels_its_handlers() -> None:
    async def scenario() -> None:
        source = ListSource(alice('a1'), alice('a2'))
        indexer = AsyncIndexer(source)
        started = asyncio.Event()
        was_cancelled = False

        @indexer.on(Post)
        async def handle(_: RecordEvent[Post.Record]) -> None:
            nonlocal was_cancelled
            started.set()
            try:
                await asyncio.sleep(1000)
            except asyncio.CancelledError:
                was_cancelled = True
                raise

        task = asyncio.create_task(indexer.run())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert was_cancelled
        assert source.is_closed
        assert source.confirmed == []

    asyncio.run(scenario())


async def _async_handler(_: t.Any) -> None: ...


class _AsyncCallable:
    async def __call__(self, _: t.Any) -> None: ...


def test_the_kind_of_the_handler_must_fit() -> None:
    indexer: t.Any = Indexer(ListSource())
    for handler in (_async_handler, _AsyncCallable()):
        for register in (indexer.on(Post), indexer.on_delete(Post), indexer.on_identity, indexer.on_invalid):
            with pytest.raises(TypeError, match='not asynchronous'):
                register(handler)

    async_indexer: t.Any = AsyncIndexer(ListSource())
    async_indexer.on(Post)(_AsyncCallable())
    with pytest.raises(TypeError, match='needs asynchronous'):
        async_indexer.on(Post)(print)


def test_wrong_settings_are_refused() -> None:
    indexer: t.Any = Indexer(ListSource())
    for actions in ((), 'create', ('delete',)):
        with pytest.raises(ValueError, match='actions'):
            indexer.on(Post, actions=actions)(print)

    with pytest.raises(TypeError, match='has no Record'):
        indexer.on(models.AppBskyFeedGetTimeline)(print)

    indexer.on(Post)(print)
    with pytest.raises(ValueError, match='another model'):
        indexer.on('app.bsky.feed.post')(print)

    options: t.Any
    for options in ({'concurrency': 0}, {'max_pending': 0}, {'on_failure': 'ignore'}):
        with pytest.raises(ValueError, match='must be'):
            Indexer(ListSource(), **options)


def test_many_events_of_one_account_do_not_block_the_loop() -> None:
    source = ListSource(alice('first'), bob('other'))
    posts: t.List[RepoEvent] = [alice(f'post{number}') for number in range(500)]
    source.deliveries[0] = (1, posts)
    indexer = AsyncIndexer(source)
    seen: t.List[str] = []

    @indexer.on(models.AppBskyFeedPost)
    async def handle(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
        seen.append(event.rkey)
        if len(seen) == 501:
            indexer.stop()

    asyncio.run(asyncio.wait_for(indexer.run(), WAIT))
    assert seen.index('other') < 100


@pytest.mark.parametrize(
    'client',
    [
        firehose._Client(base_uri='ws://test'),
        firehose._AsyncClient(base_uri='ws://test'),
        jetstream._Client(base_uri='ws://test'),
        jetstream._AsyncClient(base_uri='ws://test'),
        tap._Client('ws://test', None),
        tap._AsyncClient('ws://test', None),
    ],
)
def test_slow_handlers_do_not_look_like_a_dead_connection(client: ReconnectingMixin) -> None:
    assert client._get_connect_kwargs()['ping_timeout'] >= 300


@pytest.mark.parametrize('client', [jetstream._Client(base_uri='ws://test'), tap._Client('ws://test', None)])
def test_a_server_that_asks_to_wait_is_tried_again(client: ReconnectingMixin) -> None:
    assert not client._handle_websocket_error_or_stop(InvalidStatus(Response(429, 'Too Many Requests', Headers())))
