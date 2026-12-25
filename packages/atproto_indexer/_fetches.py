import asyncio
import threading
import typing as t
from functools import partial

from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_repo.sync import AsyncRepoTracker, RepoTracker

from atproto_indexer._connection import Events, Fail, StoppedError

_SCAN_INTERVAL: t.Final = 1.0
_SEED_INTERVAL: t.Final = 10.0
_KEY_WORKERS: t.Final = 8

_WaitingFor = t.Literal['key', 'download']


def _get_workers(downloads: int) -> t.List[_WaitingFor]:
    # lookups of keys must not wait for downloads, which may take minutes
    return [*(['key'] * _KEY_WORKERS), *(['download'] * downloads)]


class _Accounts:
    """Which repositories to synchronize.

    Args:
        tracker: Tracker that knows which are due.
        dids: Accounts to follow. None for all.
    """

    def __init__(self, tracker: t.Union[RepoTracker, AsyncRepoTracker], dids: t.Optional[t.Container[str]]) -> None:
        self._tracker = tracker
        self._dids = dids
        self._added: t.Set[str] = set()
        self._claimed: t.Set[str] = set()

    def seed_flow(self) -> Flow[None]:
        """Make the followed accounts due that the tracker does not know yet, if it is to backfill them."""
        if self._tracker.on_unknown != 'backfill' or not isinstance(self._dids, t.Iterable):
            return

        for did in list(t.cast('t.Iterable[str]', self._dids)):
            if did not in self._added:
                yield call(self._tracker.add, did)
                self._added.add(did)

    def claim_flow(self, waiting_for: _WaitingFor) -> Flow[t.Optional[str]]:
        """Get a repository that is due and that no other worker has."""
        limit = len(self._claimed) + 1
        while True:
            due: t.List[str] = yield call(self._tracker.get_due, limit, waiting_for=waiting_for)
            for did in due:
                if did not in self._claimed and (self._dids is None or did in self._dids):
                    self._claimed.add(did)
                    return did

            if len(due) < limit:
                return None

            limit *= 2

    def release(self, did: str) -> None:
        self._claimed.discard(did)


class Fetches:
    """Synchronizes the repositories that are due, several at a time."""

    def __init__(self, tracker: RepoTracker, limit: int, dids: t.Optional[t.Container[str]]) -> None:
        self._tracker = tracker
        self._limit = limit
        self._accounts = _Accounts(tracker, dids)
        self._stopping = threading.Event()
        self._changed = threading.Condition()
        self._handled: t.Set[str] = set()

    def run(self, handle: t.Callable[[Events], None], fail: Fail) -> None:
        self._start(self._seed, 'indexer-seed', fail)
        for number, waiting_for in enumerate(_get_workers(self._limit)):
            self._start(partial(self._work, waiting_for, handle), f'indexer-{waiting_for}-{number}', fail)

        self._stopping.wait()
        with self._changed:
            # downloads can not be interrupted: their threads are left alone, and what they bring is dropped
            self._changed.wait_for(lambda: not self._handled)

    def stop(self) -> None:
        with self._changed:
            self._stopping.set()

    def _start(self, target: t.Callable[[], None], name: str, fail: Fail) -> None:
        def guard() -> None:
            try:
                target()
            except StoppedError:
                pass
            except BaseException as e:  # noqa: BLE001
                fail(e)

        threading.Thread(target=guard, name=name, daemon=True).start()

    def _seed(self) -> None:
        while not self._stopping.is_set():
            run_flow(self._accounts.seed_flow())
            self._stopping.wait(_SEED_INTERVAL)

    def _work(self, waiting_for: _WaitingFor, handle: t.Callable[[Events], None]) -> None:
        while not self._stopping.is_set():
            with self._changed:
                did = run_flow(self._accounts.claim_flow(waiting_for))

            if did is None:
                self._stopping.wait(_SCAN_INTERVAL)
                continue

            try:
                self._synchronize(did, waiting_for, handle)
            finally:
                with self._changed:
                    self._accounts.release(did)
                    self._handled.discard(did)
                    self._changed.notify_all()

    def _synchronize(self, did: str, waiting_for: _WaitingFor, handle: t.Callable[[Events], None]) -> None:
        with self._tracker.synchronize(did, download=waiting_for == 'download') as events:
            with self._changed:
                if self._stopping.is_set():
                    raise StoppedError

                self._handled.add(did)

            handle(events)


class AsyncFetches:
    """Asynchronous counterpart of :class:`Fetches`."""

    def __init__(self, tracker: AsyncRepoTracker, limit: int, dids: t.Optional[t.Container[str]]) -> None:
        self._tracker = tracker
        self._limit = limit
        self._accounts = _Accounts(tracker, dids)
        self._stopping = asyncio.Event()
        self._claiming = asyncio.Lock()
        self._interruptible: t.Set[asyncio.Task[None]] = set()

    async def run(self, handle: t.Callable[[Events], t.Awaitable[None]], fail: Fail) -> None:
        work = [self._seed(), *(self._work(waiting_for, handle) for waiting_for in _get_workers(self._limit))]
        tasks = [asyncio.create_task(self._guard(coroutine, fail)) for coroutine in work]
        self._interruptible.update(tasks)
        try:
            await asyncio.wait(tasks)
        finally:
            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

    def stop(self) -> None:
        self._stopping.set()
        for task in self._interruptible:
            task.cancel()

    @staticmethod
    async def _guard(coroutine: t.Coroutine[t.Any, t.Any, None], fail: Fail) -> None:
        try:
            await coroutine
        except StoppedError:
            pass
        except BaseException as e:  # noqa: BLE001
            fail(e)

    async def _seed(self) -> None:
        while not self._stopping.is_set():
            await run_flow_async(self._accounts.seed_flow())
            await asyncio.sleep(_SEED_INTERVAL)

    async def _work(self, waiting_for: _WaitingFor, handle: t.Callable[[Events], t.Awaitable[None]]) -> None:
        while not self._stopping.is_set():
            async with self._claiming:
                did = await run_flow_async(self._accounts.claim_flow(waiting_for))

            if did is None:
                await asyncio.sleep(_SCAN_INTERVAL)
                continue

            try:
                await self._synchronize(did, waiting_for, handle)
            finally:
                self._accounts.release(did)

    async def _synchronize(
        self, did: str, waiting_for: _WaitingFor, handle: t.Callable[[Events], t.Awaitable[None]]
    ) -> None:
        task = t.cast('asyncio.Task[None]', asyncio.current_task())
        try:
            async with self._tracker.synchronize(did, download=waiting_for == 'download') as events:
                self._interruptible.discard(task)
                await handle(events)
        finally:
            self._interruptible.add(task)
