import threading
import time
import typing as t
from collections import OrderedDict

from atproto_core._effects import Flow, call

if t.TYPE_CHECKING:
    from atproto_core.did_doc import DidDocument
    from atproto_identity.did.resolver import AsyncDidResolver, DidResolver

_REFRESH_INTERVAL: t.Final = 60.0
_MAX_REFRESHED: t.Final = 10_000


class Identities:
    """DID documents of repositories. A repository can cause one request past the cache per minute."""

    def __init__(self, resolver: t.Union['DidResolver', 'AsyncDidResolver']) -> None:
        self._resolver = resolver
        self._lock = threading.Lock()
        self._refreshed: OrderedDict[str, float] = OrderedDict()

    def get_flow(self, did: str) -> Flow['DidDocument']:
        document: DidDocument = yield call(self._resolver.ensure_resolve, did)
        return document

    def find_flow(self, did: str) -> Flow['DidDocument']:
        """Get the cached document, or look it up in a way that :meth:`refresh_flow` need not do again."""
        cache = self._resolver._cache
        cached = None if cache is None else (yield call(cache.get, did))
        if cached is None or cached.expired:
            return (yield from self.refresh_flow(did))

        return (yield from self.get_flow(did))

    def refresh_flow(self, did: str) -> Flow['DidDocument']:
        """Get the document past the cache, or the cached one if it was refreshed a moment ago."""
        document: DidDocument = yield call(self._resolver.ensure_resolve, did, force_refresh=self._start_refresh(did))
        return document

    def forget_flow(self, did: str) -> Flow[None]:
        """Drop the cached document."""
        cache = self._resolver._cache
        if cache is not None:
            yield call(cache.delete, did)

    def _start_refresh(self, did: str) -> bool:
        now = time.monotonic()
        with self._lock:
            refreshed_at = self._refreshed.get(did)
            if refreshed_at is not None and now - refreshed_at < _REFRESH_INTERVAL:
                return False

            self._refreshed[did] = now
            self._refreshed.move_to_end(did)
            if len(self._refreshed) > _MAX_REFRESHED:
                self._refreshed.popitem(last=False)

            return True
