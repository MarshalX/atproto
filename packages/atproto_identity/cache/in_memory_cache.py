import threading
import typing as t
from collections import OrderedDict
from datetime import datetime, timezone

from atproto_core.did_doc import DidDocument

from atproto_identity.cache.base_cache import AsyncDidBaseCache, DidBaseCache
from atproto_identity.cache.models import CachedDid, CachedDidResult

if t.TYPE_CHECKING:
    from atproto_identity.cache.base_cache import AsyncGetDocCallback, GetDocCallback

_DEFAULT_MAX_ENTRIES: t.Final = 10_000


def _datetime_now() -> datetime:
    return datetime.now(timezone.utc)


class DidInMemoryCache(DidBaseCache):
    """In-memory DID cache that evicts the least recently used entries. Thread-safe.

    Args:
        stale_ttl: Stale TTL in seconds. Default is 1 hour.
        max_ttl: Max TTL in seconds. Default is 1 day.
        max_entries: Number of DIDs to keep. Default is 10,000.

    Raises:
        :class:`ValueError`: ``max_entries`` is less than 1.
    """

    def __init__(
        self,
        stale_ttl: t.Optional[int] = None,
        max_ttl: t.Optional[int] = None,
        *,
        max_entries: int = _DEFAULT_MAX_ENTRIES,
    ) -> None:
        super().__init__(stale_ttl, max_ttl)

        if max_entries < 1:
            raise ValueError('max_entries must be at least 1')

        self._max_entries = max_entries
        self._entries_lock = threading.Lock()
        self._cache: OrderedDict[str, CachedDid] = OrderedDict()

    def __getstate__(self) -> t.Dict[str, t.Any]:
        with self._entries_lock:
            state = {**self.__dict__, '_cache': self._cache.copy()}

        del state['_entries_lock']
        return state

    def __setstate__(self, state: t.Dict[str, t.Any]) -> None:
        self.__dict__.update(state)
        self._entries_lock = threading.Lock()

    def set(self, did: str, document: DidDocument) -> None:
        with self._entries_lock:
            self._cache[did] = CachedDid(document, _datetime_now())
            self._cache.move_to_end(did)

            if len(self._cache) > self._max_entries:
                self._cache.popitem(last=False)

    def refresh(self, did: str, get_doc_callback: 'GetDocCallback') -> None:
        doc = get_doc_callback()
        if doc:
            self.set(did, doc)

    def delete(self, did: str) -> None:
        with self._entries_lock:
            self._cache.pop(did, None)

    def clear(self) -> None:
        with self._entries_lock:
            self._cache.clear()

    def get(self, did: str) -> t.Optional[CachedDidResult]:
        with self._entries_lock:
            val = self._cache.get(did)
            if not val:
                return None

            self._cache.move_to_end(did)

        now = _datetime_now().timestamp()
        expired = now > val.updated_at.timestamp() + self.max_ttl
        stale = now > val.updated_at.timestamp() + self.stale_ttl

        return CachedDidResult(did, val.document, val.updated_at, stale, expired)


class AsyncDidInMemoryCache(AsyncDidBaseCache):
    """In-memory asynchronous DID cache that evicts the least recently used entries. Thread-safe.

    Args:
        stale_ttl: Stale TTL in seconds. Default is 1 hour.
        max_ttl: Max TTL in seconds. Default is 1 day.
        max_entries: Number of DIDs to keep. Default is 10,000.

    Raises:
        :class:`ValueError`: ``max_entries`` is less than 1.
    """

    def __init__(
        self,
        stale_ttl: t.Optional[int] = None,
        max_ttl: t.Optional[int] = None,
        *,
        max_entries: int = _DEFAULT_MAX_ENTRIES,
    ) -> None:
        super().__init__(stale_ttl, max_ttl)

        self._in_memory_cache = DidInMemoryCache(stale_ttl, max_ttl, max_entries=max_entries)

    async def set(self, did: str, document: DidDocument) -> None:
        self._in_memory_cache.set(did, document)

    async def refresh(self, did: str, get_doc_callback: 'AsyncGetDocCallback') -> None:
        doc = await get_doc_callback()
        if doc:
            await self.set(did, doc)

    async def delete(self, did: str) -> None:
        self._in_memory_cache.delete(did)

    async def clear(self) -> None:
        self._in_memory_cache.clear()

    async def get(self, did: str) -> t.Optional[CachedDidResult]:
        return self._in_memory_cache.get(did)
