import asyncio
import multiprocessing
import sqlite3
import threading
import time
import typing as t
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import pytest
import typing_extensions as te
from atproto_client import models
from atproto_server import events
from atproto_server._tail import _Recent
from atproto_server.context import Context
from atproto_server.events import (
    AsyncEventLog,
    EventLog,
    EventRange,
    MemoryEventStore,
    SQLiteEventStore,
    StoredEvent,
)
from atproto_server.exceptions import ConsumerTooSlowError, InvalidRequestError

from tests.test_atproto_server.helpers import failing, make_request, returning

Labels = models.ComAtprotoLabelSubscribeLabels.Labels
Info = models.ComAtprotoLabelSubscribeLabels.Info
Message = models.ComAtprotoLabelSubscribeLabels.Message
Store = t.Union[MemoryEventStore, SQLiteEventStore]
StoreFactory = t.Callable[..., Store]

_MODULE = models.ComAtprotoLabelSubscribeLabels
_LONG = 60.0
_WRITERS = 4
_EVENTS_PER_WRITER = 25


@pytest.fixture(params=['memory', 'sqlite'])
def create_store(request: pytest.FixtureRequest, tmp_path: Path) -> StoreFactory:
    if request.param == 'memory':
        return MemoryEventStore

    return partial(SQLiteEventStore, tmp_path / 'events.db')


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> t.List[float]:
    now = [1_000_000.0]
    monkeypatch.setattr(events.time, 'time', lambda: now[0])
    return now


def _create_event(name: str = 'spam') -> Labels:
    label = models.ComAtprotoLabelDefs.Label(
        cts='2026-01-01T00:00:00.000Z', src='did:plc:labeler', uri='at://did:plc:alice', val=name
    )
    return Labels(seq=0, labels=[label])


def _create_context() -> 'Context[None]':
    return Context(_MODULE.Main, make_request(_MODULE.Main.nsid), None)


def _get_seqs(messages: t.Iterable[Message]) -> t.List[int]:
    return [message.seq for message in messages if isinstance(message, Labels)]


def _take(log: 'EventLog[Message]', cursor: t.Optional[int], count: int) -> t.List[Message]:
    messages = log.subscribe(cursor, _create_context())
    return [next(messages) for _ in range(count)]


async def _take_async(log: 'AsyncEventLog[Message]', cursor: t.Optional[int], count: int) -> t.List[Message]:
    messages = log.subscribe(cursor, _create_context())
    try:
        return [await asyncio.wait_for(messages.__anext__(), _LONG) for _ in range(count)]
    finally:
        await messages.aclose()


async def _wait_for_reader(log: 'AsyncEventLog[Message]') -> None:
    for _ in range(int(_LONG * 1000)):
        if log._tail._waiting:
            return

        await asyncio.sleep(0.001)

    raise TimeoutError('Nobody reads the log')


class _Changed(threading.Condition):
    """Condition that waits long enough to tell a wake-up from the end of a wait."""

    def __init__(self) -> None:
        super().__init__()
        self.has_waiter = threading.Event()
        self.wake_ups: t.List[bool] = []

    @te.override
    def wait(self, timeout: t.Optional[float] = None) -> bool:
        self.has_waiter.set()
        is_awake = super().wait(_LONG)
        self.wake_ups.append(is_awake)
        return is_awake


def _append_in_process(path: str, count: int) -> None:
    log = EventLog(_MODULE, SQLiteEventStore(path))
    for _ in range(count):
        log.append(_create_event())


def _start_process(path: Path, count: int) -> t.Any:
    process = multiprocessing.get_context('spawn').Process(target=_append_in_process, args=(str(path), count))
    process.start()
    return process


def test_store_numbers_events_from_one(create_store: StoreFactory) -> None:
    store = create_store()

    assert store.get_range() == EventRange(1, 0)
    assert [store.append(b'a'), store.append(b'b')] == [1, 2]
    assert store.get_range() == EventRange(1, 2)
    assert list(store.read(0, 10)) == [StoredEvent(1, b'a'), StoredEvent(2, b'b')]
    assert list(store.read(1, 10)) == [StoredEvent(2, b'b')]
    assert list(store.read(0, 1)) == [StoredEvent(1, b'a')]
    assert list(store.read(2, 10)) == []


def test_store_keeps_the_last_events(create_store: StoreFactory) -> None:
    store = create_store(max_count=2)
    for _ in range(5):
        store.append(b'')

    assert store.get_range() == EventRange(4, 5)
    assert [event.seq for event in store.read(0, 10)] == [4, 5]


def test_store_deletes_old_events(create_store: StoreFactory, clock: t.List[float]) -> None:
    store = create_store(max_age=10)
    store.append(b'')
    clock[0] += 6
    store.append(b'')
    clock[0] += 6

    assert store.get_range() == EventRange(2, 2)
    store.append(b'')
    assert [event.seq for event in store.read(0, 10)] == [2, 3]


def test_store_never_reuses_numbers(create_store: StoreFactory, clock: t.List[float]) -> None:
    store = create_store(max_age=10)
    store.append(b'')
    store.append(b'')
    clock[0] += 11

    assert store.get_range() == EventRange(3, 2)
    assert store.append(b'') == 3


def test_clock_that_goes_back_removes_nothing(create_store: StoreFactory, clock: t.List[float]) -> None:
    store = create_store(max_age=10)
    store.append(b'')
    clock[0] -= 5
    store.append(b'')
    store.append(b'')

    assert store.get_range() == EventRange(1, 3)


def test_page_is_bounded_in_bytes(create_store: StoreFactory) -> None:
    store = create_store()
    for _ in range(3):
        store.append(bytes(events._PAGE_SIZE // 2))
    store.append(bytes(events._PAGE_SIZE * 2))

    assert [event.seq for event in store.read(0, 10)] == [1, 2]
    assert [event.seq for event in store.read(2, 10)] == [3, 4]
    assert [event.seq for event in store.read(3, 10)] == [4]


@pytest.mark.parametrize('options', [{'max_age': 0}, {'max_age': -1}, {'max_count': 0}])
def test_store_refuses_to_keep_nothing(create_store: StoreFactory, options: t.Dict[str, int]) -> None:
    with pytest.raises(ValueError, match='max_'):
        create_store(**options)


def test_sqlite_store_survives_a_restart(tmp_path: Path) -> None:
    first = SQLiteEventStore(tmp_path / 'events.db', max_count=1)
    first.append(b'a')
    first.append(b'b')
    first.close()

    second = SQLiteEventStore(tmp_path / 'events.db', max_count=1)
    assert second.get_range() == EventRange(2, 2)
    assert second.append(b'c') == 3


def test_failed_append_leaves_no_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = SQLiteEventStore(tmp_path / 'events.db')
    store.append(b'')

    def fail(*_: object) -> t.NoReturn:
        raise sqlite3.OperationalError('disk is full')

    with monkeypatch.context() as patch:
        patch.setattr(store, '_get_first', fail)
        with pytest.raises(sqlite3.OperationalError):
            store.append(b'')

    assert store.append(b'') == 2


def test_log_assigns_the_number(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store())
    assert log.append(_create_event('one')) == 1
    assert log.append(_create_event('two')) == 2

    first, second = _take(log, 0, 2)
    assert first == _create_event('one').model_copy(update={'seq': 1})
    assert second == _create_event('two').model_copy(update={'seq': 2})


def test_log_refuses_a_message_that_is_not_an_event() -> None:
    log = EventLog(_MODULE, MemoryEventStore())
    with pytest.raises(ValueError, match='Info is not an event'):
        log.append(Info(name='OutdatedCursor'))
    with pytest.raises(ValueError, match='Label is not an event'):
        log.append(t.cast('Labels', _create_event().labels[0]))

    assert log.append(_create_event()) == 1


def test_no_cursor_means_only_new_events(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store())
    log.append(_create_event())

    with ThreadPoolExecutor() as executor:
        messages = log.subscribe(None, _create_context())
        waiting = executor.submit(next, messages)
        while not log._tail._last:
            time.sleep(0.001)

        time.sleep(0.05)
        assert not waiting.done()
        log.append(_create_event())
        assert _get_seqs([waiting.result(_LONG)]) == [2]


@pytest.mark.parametrize('cursor', [0, -1, -(2**70)])
def test_low_cursor_starts_from_the_first_event(create_store: StoreFactory, cursor: int) -> None:
    log = EventLog(_MODULE, create_store())
    log.append(_create_event())

    assert _get_seqs(_take(log, cursor, 1)) == [1]


@pytest.mark.parametrize('cursor', [2, 2**70])
def test_cursor_in_the_future(create_store: StoreFactory, cursor: int) -> None:
    log = EventLog(_MODULE, create_store())
    log.append(_create_event())

    with pytest.raises(InvalidRequestError) as error:
        _take(log, cursor, 1)
    assert error.value.error == 'FutureCursor'

    asynchronous = AsyncEventLog(_MODULE, create_store())
    with pytest.raises(InvalidRequestError):
        asyncio.run(_take_async(asynchronous, max(cursor, 2), 1))


def test_outdated_cursor(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store(max_count=2))
    for _ in range(5):
        log.append(_create_event())

    info, *messages = _take(log, 2, 3)
    assert isinstance(info, Info)
    assert info.name == 'OutdatedCursor'
    assert _get_seqs(messages) == [4, 5]


def test_cursor_right_before_the_first_event_is_not_outdated(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store(max_count=2))
    for _ in range(5):
        log.append(_create_event())

    assert _get_seqs(_take(log, 3, 2)) == [4, 5]


def test_reader_that_is_overtaken_by_retention_is_dropped(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store(max_count=3))
    log.append(_create_event())
    messages = log.subscribe(0, _create_context())
    assert _get_seqs([next(messages)]) == [1]

    for _ in range(events._PAGE_LENGTH + 5):
        log.append(_create_event())
    with pytest.raises(ConsumerTooSlowError):
        next(messages)


def test_waiting_reader_stops_when_the_client_leaves() -> None:
    log = EventLog(_MODULE, MemoryEventStore(), poll_interval=0.01)
    ctx = _create_context()
    with ThreadPoolExecutor() as executor:
        waiting = executor.submit(lambda: list(log.subscribe(None, ctx)))
        time.sleep(0.05)
        assert not waiting.done()

        ctx.request.cancelled = True
        assert waiting.result(_LONG) == []


def test_waiting_thread_looks_for_its_client_every_second() -> None:
    log = EventLog(_MODULE, MemoryEventStore(), poll_interval=_LONG)
    ctx = _create_context()
    waits: t.List[t.Optional[float]] = []

    class Changed(threading.Condition):
        @te.override
        def wait(self, timeout: t.Optional[float] = None) -> bool:
            waits.append(timeout)
            ctx.request.cancelled = True
            return False

    log._tail._changed = Changed()
    assert list(log.subscribe(None, ctx)) == []
    assert waits == [1.0]


def test_slow_reader_holds_one_page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = SQLiteEventStore(tmp_path / 'events.db')
    log = EventLog(_MODULE, store)
    for _ in range(events._PAGE_LENGTH * 3):
        log.append(_create_event())

    pages: t.List[int] = []
    read = store.read

    def spy(after: int, limit: int) -> t.Sequence[StoredEvent]:
        page = read(after, limit)
        pages.append(len(page))
        return page

    monkeypatch.setattr(store, 'read', spy)
    messages = log.subscribe(0, _create_context())
    for _ in range(events._PAGE_LENGTH):
        next(messages)
    assert pages == [events._PAGE_LENGTH]

    next(messages)
    assert pages == [events._PAGE_LENGTH] * 2


def test_readers_share_the_polls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = SQLiteEventStore(tmp_path / 'events.db')
    polls: t.List[None] = []
    get_range = store.get_range

    def spy() -> EventRange:
        polls.append(None)
        return get_range()

    monkeypatch.setattr(store, 'get_range', spy)
    log = AsyncEventLog(_MODULE, store, poll_interval=0.1)

    async def scenario() -> None:
        started_at = time.monotonic()
        readers = [asyncio.ensure_future(_take_async(log, None, 1)) for _ in range(20)]
        while len(polls) < len(readers) + 15:  # noqa: ASYNC110
            await asyncio.sleep(0.001)

        # every reader looks once on its own when it starts
        assert len(polls) - len(readers) <= (time.monotonic() - started_at) / 0.1 + 1

        await log.append(_create_event())
        assert [_get_seqs(messages) for messages in await asyncio.gather(*readers)] == [[1]] * 20

    asyncio.run(scenario())


def test_wake_does_not_wait_for_the_next_poll(tmp_path: Path) -> None:
    reading = AsyncEventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'), poll_interval=_LONG * 10)
    writing = AsyncEventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'))

    async def scenario() -> None:
        reader = asyncio.ensure_future(_take_async(reading, 0, 1))
        await _wait_for_reader(reading)

        await writing.append(_create_event())
        await asyncio.to_thread(reading.wake)
        assert _get_seqs(await reader) == [1]

    asyncio.run(scenario())


@pytest.mark.parametrize('is_foreign', [False, True])
def test_waiting_thread_is_woken(tmp_path: Path, is_foreign: bool) -> None:
    log = EventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'), poll_interval=_LONG * 10)
    other = EventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'))
    changed = log._tail._changed = _Changed()

    with ThreadPoolExecutor() as executor:
        reader = executor.submit(_take, log, 0, 1)
        assert changed.has_waiter.wait(_LONG)

        (other if is_foreign else log).append(_create_event())
        if is_foreign:
            log.wake()

        assert _get_seqs(reader.result(_LONG * 2)) == [1]
    assert changed.wake_ups == [True]


def test_append_wakes_a_waiting_task(create_store: StoreFactory) -> None:
    log = AsyncEventLog(_MODULE, create_store(), poll_interval=_LONG * 10)

    async def scenario() -> None:
        reader = asyncio.ensure_future(_take_async(log, 0, 1))
        await _wait_for_reader(log)
        await log.append(_create_event())
        assert _get_seqs(await reader) == [1]

    asyncio.run(scenario())


@pytest.mark.parametrize('is_foreign', [False, True])
def test_event_between_the_read_and_the_wait(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, is_foreign: bool) -> None:
    log = EventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'), poll_interval=_LONG * 10)
    other = EventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'))
    changed = log._tail._changed = _Changed()
    wait = log._tail._wait

    def append_and_wait(position: int) -> None:
        (other if is_foreign else log).append(_create_event())
        if is_foreign:
            log.wake()

        wait(position)

    monkeypatch.setattr(log._tail, '_wait', append_and_wait)
    assert _get_seqs(_take(log, 0, 1)) == [1]
    assert changed.wake_ups == []


@pytest.mark.parametrize('is_foreign', [False, True])
def test_event_between_the_read_and_the_wait_of_a_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, is_foreign: bool
) -> None:
    log = AsyncEventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'), poll_interval=_LONG * 10)
    other = AsyncEventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'))
    wait = log._tail._wait

    async def append_and_wait(position: int) -> None:
        await (other if is_foreign else log).append(_create_event())
        if is_foreign:
            log.wake()

        await wait(position)

    monkeypatch.setattr(log._tail, '_wait', append_and_wait)
    assert _get_seqs(asyncio.run(_take_async(log, 0, 1))) == [1]


def test_reader_of_a_closed_event_loop_disturbs_nobody() -> None:
    log = AsyncEventLog(_MODULE, MemoryEventStore(), poll_interval=_LONG * 10)
    loop = asyncio.new_event_loop()
    log._tail._waiting.add(loop.create_future())
    loop.close()

    async def scenario() -> None:
        reader = asyncio.ensure_future(_take_async(log, 0, 1))
        while len(log._tail._waiting) < 2:  # noqa: ASYNC110
            await asyncio.sleep(0.001)

        assert await log.append(_create_event()) == 1
        assert _get_seqs(await reader) == [1]

    asyncio.run(scenario())


def test_cancelled_reader_leaves_nothing_behind() -> None:
    log = AsyncEventLog(_MODULE, MemoryEventStore())

    async def scenario() -> None:
        reader = asyncio.ensure_future(_take_async(log, None, 1))
        await _wait_for_reader(log)

        reader.cancel()
        await asyncio.gather(reader, return_exceptions=True)
        assert not log._tail._waiting

    asyncio.run(scenario())


def test_concurrent_writers_in_threads(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store())
    total = _WRITERS * _EVENTS_PER_WRITER
    numbers: t.List[int] = []

    def write() -> None:
        numbers.extend(log.append(_create_event()) for _ in range(_EVENTS_PER_WRITER))

    with ThreadPoolExecutor() as executor:
        readers = [executor.submit(_take, log, 0, total) for _ in range(3)]
        writers = [threading.Thread(target=write) for _ in range(_WRITERS)]
        for writer in writers:
            writer.start()
        for writer in writers:
            writer.join()

        assert sorted(numbers) == list(range(1, total + 1))
        for reader in readers:
            assert _get_seqs(reader.result(_LONG)) == list(range(1, total + 1))


def test_concurrent_asynchronous_writers(create_store: StoreFactory) -> None:
    log = AsyncEventLog(_MODULE, create_store())
    total = _WRITERS * _EVENTS_PER_WRITER

    async def write() -> None:
        for _ in range(_EVENTS_PER_WRITER):
            await log.append(_create_event())

    async def scenario() -> None:
        readers = [asyncio.ensure_future(_take_async(log, 0, total)) for _ in range(3)]
        await asyncio.gather(*(write() for _ in range(_WRITERS)))
        for messages in await asyncio.gather(*readers):
            assert _get_seqs(messages) == list(range(1, total + 1))

    asyncio.run(scenario())


def test_writers_in_several_processes(tmp_path: Path) -> None:
    path = tmp_path / 'events.db'
    log = EventLog(_MODULE, SQLiteEventStore(path), poll_interval=0.02)
    log.append(_create_event())
    total = 1 + 3 * _EVENTS_PER_WRITER

    with ThreadPoolExecutor() as executor:
        reader = executor.submit(_take, log, 0, total)
        process = _start_process(path, 2 * _EVENTS_PER_WRITER)
        for _ in range(_EVENTS_PER_WRITER):
            log.append(_create_event())

        assert _get_seqs(reader.result(_LONG)) == list(range(1, total + 1))
        process.join(_LONG)
        assert process.exitcode == 0


def test_asynchronous_reader_sees_another_process(tmp_path: Path) -> None:
    path = tmp_path / 'events.db'

    async def scenario() -> None:
        log = AsyncEventLog(_MODULE, SQLiteEventStore(path), poll_interval=0.02)
        reader = asyncio.ensure_future(_take_async(log, None, 3))
        await _wait_for_reader(log)

        process = _start_process(path, 3)
        assert _get_seqs(await reader) == [1, 2, 3]
        await asyncio.to_thread(process.join, _LONG)

    asyncio.run(scenario())


class _AsyncStore:
    """Store that a user could write."""

    def __init__(self) -> None:
        self._store = MemoryEventStore()

    async def append(self, payload: bytes) -> int:
        await asyncio.sleep(0)
        return self._store.append(payload)

    async def read(self, after: int, limit: int) -> t.Sequence[StoredEvent]:
        await asyncio.sleep(0)
        return self._store.read(after, limit)

    async def get_range(self) -> EventRange:
        await asyncio.sleep(0)
        return self._store.get_range()


def test_asynchronous_store() -> None:
    log = AsyncEventLog(_MODULE, _AsyncStore())

    async def scenario() -> None:
        reader = asyncio.ensure_future(_take_async(log, 0, 2))
        await log.append(_create_event())
        await log.append(_create_event())
        assert _get_seqs(await reader) == [1, 2]

    asyncio.run(scenario())


def test_synchronous_log_refuses_an_asynchronous_store() -> None:
    with pytest.raises(TypeError, match='AsyncEventLog'):
        EventLog(_MODULE, t.cast('t.Any', _AsyncStore()))


def test_store_that_breaks_its_promise_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    store = MemoryEventStore()
    store.append(b'')
    monkeypatch.setattr(store, 'read', returning([]))

    with pytest.raises(RuntimeError, match='returned nothing after 0'):
        _take(EventLog(_MODULE, store), 0, 1)


def test_poll_interval_must_be_positive() -> None:
    with pytest.raises(ValueError, match='poll_interval'):
        EventLog(_MODULE, MemoryEventStore(), poll_interval=0)


def test_live_readers_do_not_read_the_store(create_store: StoreFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    store = create_store()
    log = AsyncEventLog(_MODULE, store)
    count = events._PAGE_LENGTH // 2

    async def scenario() -> None:
        readers = [asyncio.ensure_future(_take_async(log, None, count)) for _ in range(5)]
        while len(log._tail._waiting) < len(readers):  # noqa: ASYNC110
            await asyncio.sleep(0.001)

        monkeypatch.setattr(store, 'read', failing(AssertionError()))
        for _ in range(count):
            await log.append(_create_event())
        for messages in await asyncio.gather(*readers):
            assert _get_seqs(messages) == list(range(1, count + 1))

    asyncio.run(scenario())


def test_reader_behind_the_recent_events_reads_the_store(create_store: StoreFactory) -> None:
    log = EventLog(_MODULE, create_store())
    count = events._PAGE_LENGTH * 2 + 50
    for _ in range(count):
        log.append(_create_event())

    assert _get_seqs(_take(log, 0, count)) == list(range(1, count + 1))


def test_events_of_two_logs_in_turn(tmp_path: Path) -> None:
    first = EventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'), poll_interval=0.01)
    second = EventLog(_MODULE, SQLiteEventStore(tmp_path / 'events.db'), poll_interval=0.01)
    for log in (first, second, first, first, second, second, first):
        log.append(_create_event())

    assert _get_seqs(_take(first, 0, 7)) == _get_seqs(_take(second, 0, 7)) == [1, 2, 3, 4, 5, 6, 7]


def test_recent_events_stay_small_and_without_gaps() -> None:
    recent: _Recent[StoredEvent] = _Recent()

    def get_seqs(after: int) -> t.List[int]:
        return [event.seq for event in recent.read(after)]

    assert get_seqs(0) == []
    for seq in (1, 2, 5, 4, 6):
        recent.add(StoredEvent(seq, b''))
    assert get_seqs(3) == []
    assert get_seqs(4) == [5, 6]
    assert get_seqs(6) == []

    for seq in range(7, 300):
        recent.add(StoredEvent(seq, b''))
    assert get_seqs(198) == []
    assert get_seqs(199) == list(range(200, 300))

    recent.add(StoredEvent(300, bytes(2 * 1024 * 1024)))
    assert get_seqs(298) == []
    assert get_seqs(299) == [300]
