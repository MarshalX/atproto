import inspect
import typing as t

from atproto_core._sqlite import run_in_thread

from atproto_repo.sync.state import AsyncSyncStateStore, MemorySyncState, Reason, Records, RepoState, SyncStateStore


class _ThreadedState:
    """Storage that blocks, used from an event loop."""

    def __init__(self, store: SyncStateStore) -> None:
        self._store = store

    async def get(self, did: str) -> t.Optional[RepoState]:
        return await run_in_thread(self._store.get, did)

    async def save(self, state: RepoState, records: Records) -> None:
        await run_in_thread(self._store.save, state, records)

    async def get_records(self, did: str) -> t.Dict[str, str]:
        return await run_in_thread(self._store.get_records, did)

    async def get_due(self, now: float, limit: int) -> t.List[str]:
        return await run_in_thread(self._store.get_due, now, limit)

    async def count_waiting(self) -> t.Dict[Reason, int]:
        return await run_in_thread(self._store.count_waiting)

    async def get_cursor(self, source: str) -> t.Optional[int]:
        return await run_in_thread(self._store.get_cursor, source)

    async def set_cursor(self, source: str, cursor: int) -> None:
        await run_in_thread(self._store.set_cursor, source, cursor)


def to_async_store(
    store: t.Union[SyncStateStore, AsyncSyncStateStore],
) -> t.Union[SyncStateStore, AsyncSyncStateStore]:
    if isinstance(store, MemorySyncState) or inspect.iscoroutinefunction(store.save):
        return store

    return _ThreadedState(t.cast('SyncStateStore', store))
