import asyncio
import threading
import time
import typing as t
from dataclasses import dataclass

import typing_extensions as te
from atproto_core._effects import run_flow, run_flow_async
from atproto_core._timeouts import wait_for

from atproto_indexer._connection import (
    AsyncChanges,
    AsyncConnection,
    AsyncDelivery,
    Connection,
    Events,
    StoppedError,
    StopSignal,
    SyncChanges,
    SyncDelivery,
    logger,
)
from atproto_indexer._handlers import Dispatcher
from atproto_indexer._schedule import Schedule
from atproto_indexer.exceptions import IndexerError

_SAVE_INTERVAL: t.Final = 1.0
_POLL_INTERVAL: t.Final = 0.2


@dataclass(frozen=True)
class RunOptions:
    concurrency: int
    max_pending: int
    stop_timeout: float


class _StopEvent(te.Protocol):
    def is_set(self) -> bool: ...

    def set(self) -> None: ...


class _BaseRun:
    def __init__(self, stop_event: _StopEvent) -> None:
        self._stop_event = stop_event
        self._failure: t.Optional[BaseException] = None

    def _fail(self, error: BaseException) -> None:
        """Stop because of an error. The first one is raised in the end."""
        if isinstance(error, asyncio.CancelledError):
            if self._stop_event.is_set():
                return

            error = IndexerError('A task of the indexer was cancelled')
        if self._failure is None:
            self._failure = error
        else:
            logger.warning('Another failure during the stop: %r', error)

        self._stop_event.set()

    def _raise_failure(self) -> None:
        if self._failure is not None:
            raise self._failure


class Run(_BaseRun):
    """One run of :class:`Indexer`, from its start to its stop."""

    def __init__(self, connection: Connection, dispatcher: Dispatcher, options: RunOptions) -> None:
        self._stopping = threading.Event()
        super().__init__(self._stopping)
        self._connection = connection
        self._dispatcher = dispatcher
        self._options = options
        self._schedule: Schedule[SyncChanges] = Schedule(options.max_pending)
        self._saved_cursor: t.Optional[int] = None

        self._is_stop_requested = False
        self._lock = threading.Lock()
        self._has_room = threading.Condition(self._lock)
        self._has_ready = threading.Condition(self._lock)
        self._stop = StopSignal(self._stopping.is_set, self._stopping.wait)

    def request_stop(self) -> None:
        # a signal handler may interrupt the thread that holds the lock of an event
        self._is_stop_requested = True

    def run(self) -> None:
        receiver = self._start(self._receive, 'indexer-receive')
        workers = [self._start(self._work, f'indexer-work-{n}') for n in range(self._options.concurrency)]
        workers.append(self._start(lambda: self._connection.maintain(self._handle, self._fail), 'indexer-maintain'))
        try:
            self._wait()
        except Exception as e:  # noqa: BLE001
            self._fail(e)
        finally:
            self._shut_down(receiver, workers)

        self._raise_failure()

    def _start(self, target: t.Callable[[], None], name: str) -> threading.Thread:
        thread = threading.Thread(target=self._guard, args=(target,), name=name, daemon=True)
        thread.start()
        return thread

    def _guard(self, target: t.Callable[[], None]) -> None:
        try:
            target()
        except StoppedError:
            pass
        except BaseException as e:  # noqa: BLE001
            self._fail(e)

    def _receive(self) -> None:
        cursor = self._connection.load_cursor()
        self._saved_cursor = cursor
        with self._lock:
            self._schedule.begin(cursor)

        self._connection.receive(cursor, self._emit)
        if not self._stopping.is_set():
            raise IndexerError('The source ended by itself')

    def _wait(self) -> None:
        save_at = time.monotonic() + _SAVE_INTERVAL
        while not self._is_stop_requested and not self._stopping.wait(_POLL_INTERVAL):
            if time.monotonic() >= save_at:
                self._save_cursor()
                save_at = time.monotonic() + _SAVE_INTERVAL

    def _shut_down(self, receiver: threading.Thread, workers: t.List[threading.Thread]) -> None:
        with self._lock:
            self._stopping.set()
            self._has_room.notify_all()
            self._has_ready.notify_all()

        self._connection.wind_down()
        deadline = time.monotonic() + self._options.stop_timeout
        for thread in workers:
            thread.join(max(0.0, deadline - time.monotonic()))

        if any(thread.is_alive() for thread in workers):
            logger.warning('Left handlers that did not end in %s s', self._options.stop_timeout)

        self._connection.stop()
        receiver.join(_SAVE_INTERVAL)
        try:
            self._save_cursor()
        except Exception as e:  # noqa: BLE001
            self._fail(e)
        finally:
            self._connection.close()

    def _save_cursor(self) -> None:
        with self._lock:
            cursor = self._schedule.cursor

        if cursor is not None and cursor != self._saved_cursor:
            self._connection.save_cursor(cursor)
            self._saved_cursor = cursor

    def _emit(self, delivery: SyncDelivery) -> None:
        with self._lock:
            self._has_room.wait_for(lambda: self._stopping.is_set() or self._schedule.has_room)
            if self._stopping.is_set():
                return

            self._schedule.add(delivery)
            self._has_ready.notify()

    def _take(self) -> SyncDelivery:
        with self._lock:
            self._has_ready.wait_for(lambda: self._stopping.is_set() or self._schedule.has_ready)
            if self._stopping.is_set():
                raise StoppedError

            return self._schedule.take()

    def _work(self) -> None:
        while True:
            delivery = self._take()
            if delivery.changes is not None:
                with delivery.changes as events:
                    self._handle(events)

            self._connection.confirm(delivery)
            with self._lock:
                self._schedule.finish(delivery)
                self._has_ready.notify()
                self._has_room.notify()

    def _handle(self, events: Events) -> None:
        run_flow(self._dispatcher.handle_flow(events, self._stop))


class AsyncRun(_BaseRun):
    """One run of :class:`AsyncIndexer`, from its start to its stop."""

    def __init__(self, connection: AsyncConnection, dispatcher: Dispatcher, options: RunOptions) -> None:
        self._stopping = asyncio.Event()
        super().__init__(self._stopping)
        self._connection = connection
        self._dispatcher = dispatcher
        self._options = options
        self._schedule: Schedule[AsyncChanges] = Schedule(options.max_pending)
        self._saved_cursor: t.Optional[int] = None

        self._lock = asyncio.Lock()
        self._has_room = asyncio.Condition(self._lock)
        self._has_ready = asyncio.Condition(self._lock)
        self._stop = StopSignal(self._stopping.is_set, self._pause)

    def request_stop(self) -> None:
        self._stopping.set()

    async def run(self) -> None:
        readers = [self._start(self._receive()), self._start(self._save_regularly())]
        workers = [self._start(self._work()) for _ in range(self._options.concurrency)]
        workers.append(self._start(self._connection.maintain(self._handle, self._fail)))
        timeout = 0.0
        try:
            await self._stopping.wait()
            timeout = self._options.stop_timeout
        finally:
            await self._shut_down(readers, workers, timeout)

        self._raise_failure()

    def _start(self, coroutine: t.Coroutine[t.Any, t.Any, None]) -> 'asyncio.Task[None]':
        return asyncio.create_task(self._guard(coroutine))

    async def _guard(self, coroutine: t.Coroutine[t.Any, t.Any, None]) -> None:
        try:
            await coroutine
        except StoppedError:
            pass
        except BaseException as e:  # noqa: BLE001
            self._fail(e)

    async def _shut_down(
        self, readers: t.List['asyncio.Task[None]'], workers: t.List['asyncio.Task[None]'], timeout: float
    ) -> None:
        self._stopping.set()
        async with self._lock:
            self._has_room.notify_all()
            self._has_ready.notify_all()

        self._connection.wind_down()
        try:
            _, late = await asyncio.wait(workers, timeout=timeout)
            if late and timeout:
                logger.warning('Cancelled handlers that did not end in %s s', timeout)
        finally:
            for task in (*workers, *readers):
                task.cancel()

            await asyncio.gather(*workers, *readers, return_exceptions=True)

        await self._connection.stop()
        try:
            await self._save_cursor()
        except Exception as e:  # noqa: BLE001
            self._fail(e)
        finally:
            await self._connection.close()

    async def _receive(self) -> None:
        cursor = await self._connection.load_cursor()
        self._saved_cursor = cursor
        self._schedule.begin(cursor)
        await self._connection.receive(cursor, self._emit)
        if not self._stopping.is_set():
            raise IndexerError('The source ended by itself')

    async def _save_regularly(self) -> None:
        while True:
            await asyncio.sleep(_SAVE_INTERVAL)
            await self._save_cursor()

    async def _save_cursor(self) -> None:
        cursor = self._schedule.cursor
        if cursor is not None and cursor != self._saved_cursor:
            await self._connection.save_cursor(cursor)
            self._saved_cursor = cursor

    async def _emit(self, delivery: AsyncDelivery) -> None:
        async with self._lock:
            await self._has_room.wait_for(lambda: self._stopping.is_set() or self._schedule.has_room)
            if self._stopping.is_set():
                return

            self._schedule.add(delivery)
            self._has_ready.notify()

    async def _take(self) -> AsyncDelivery:
        async with self._lock:
            await self._has_ready.wait_for(lambda: self._stopping.is_set() or self._schedule.has_ready)
            if self._stopping.is_set():
                raise StoppedError

            return self._schedule.take()

    async def _work(self) -> None:
        while True:
            delivery = await self._take()
            if delivery.changes is not None:
                async with delivery.changes as events:
                    await self._handle(events)

            await self._connection.confirm(delivery)
            async with self._lock:
                self._schedule.finish(delivery)
                self._has_ready.notify()
                self._has_room.notify()

    async def _handle(self, events: Events) -> None:
        await run_flow_async(self._dispatcher.handle_flow(events, self._stop))

    async def _pause(self, seconds: float) -> bool:
        try:
            await wait_for(self._stopping.wait(), seconds)
        except asyncio.TimeoutError:
            return False

        return True
