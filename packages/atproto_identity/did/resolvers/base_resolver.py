import typing as t
from abc import ABC, abstractmethod

from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core.did_doc import DidDocument, is_valid_did_doc
from atproto_core.exceptions import AtProtocolError
from atproto_core.uri.space import is_did
from pydantic_core import from_json

from atproto_identity.cache.in_memory_cache import DidInMemoryCache
from atproto_identity.did.atproto_data import ensure_atproto_document, ensure_atproto_key
from atproto_identity.exceptions import DidNotFoundError, PoorlyFormattedDidDocumentError, PoorlyFormattedDidError

if t.TYPE_CHECKING:
    from atproto_identity.cache.base_cache import AsyncDidBaseCache, DidBaseCache
    from atproto_identity.cache.models import CachedDidResult
    from atproto_identity.did.atproto_data import AtprotoData

_DID_KEY_PREFIX = 'did:key:'
_REFRESH_RETRY_DELAY: t.Final = 30


def ensure_did(did: str) -> None:
    if not is_did(did):
        raise PoorlyFormattedDidError(f'Invalid DID {did!r}')


def _is_retry_delayed(cached_result: 'CachedDidResult', failure: t.Optional['CachedDidResult']) -> bool:
    if failure is None or failure.updated_at.timestamp() < cached_result.updated_at.timestamp():
        return False

    is_delay_over = failure.stale
    return not is_delay_over


def _resolve_flow(
    resolver: t.Union['BaseResolver', 'AsyncBaseResolver'], did: str, force_refresh: bool
) -> Flow[t.Optional['DidDocument']]:
    cache = resolver._cache

    if cache is not None and not force_refresh:
        cached_result: t.Optional[CachedDidResult] = yield call(cache.get, did)
        if cached_result is not None and cached_result.stale and not cached_result.expired:
            if _is_retry_delayed(cached_result, resolver._refresh_failures.get(did)):
                return cached_result.document

            try:
                exists: bool = yield call(resolver._refresh, cache, did)
            except AtProtocolError:
                resolver._refresh_failures.set(did, cached_result.document)
                return cached_result.document

            if not exists:
                return None

            cached_result = yield call(cache.get, did)

        if cached_result is not None and not cached_result.expired:
            return cached_result.document

    did_doc: t.Optional[DidDocument] = yield call(resolver.resolve_no_cache, did)
    if cache is not None and did_doc is None:
        yield call(cache.delete, did)
    elif cache is not None:
        yield call(cache.set, did, did_doc)

    return did_doc


class _BaseResolver:
    def __init__(self) -> None:
        self._refresh_failures = DidInMemoryCache(stale_ttl=_REFRESH_RETRY_DELAY)

    @staticmethod
    def _decode_did_doc_json(did: str, content: bytes) -> t.Dict[str, t.Any]:
        try:
            value = from_json(content)
        except ValueError as e:
            raise PoorlyFormattedDidDocumentError(f'DID document for DID {did} is not JSON') from e

        if not isinstance(value, dict):
            raise PoorlyFormattedDidDocumentError(f'Invalid DID document for DID {did}')

        return value

    @staticmethod
    def validate_did_doc(did: str, value: t.Dict[str, t.Any]) -> 'DidDocument':
        # it performs double parsing, but it's ok for now
        if not is_valid_did_doc(value):
            raise PoorlyFormattedDidDocumentError(f'Invalid DID document for DID {did}')

        did_doc = DidDocument.from_dict(value)
        if did_doc.id != did:
            raise PoorlyFormattedDidDocumentError(f'Invalid DID document for DID {did}')

        return did_doc


class BaseResolver(_BaseResolver, ABC):
    def __init__(self, cache: t.Optional['DidBaseCache'] = None) -> None:
        super().__init__()
        self._cache = cache

    @abstractmethod
    def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        raise NotImplementedError

    def resolve_no_cache(self, did: str) -> t.Optional['DidDocument']:
        """Resolve DID without a cache.

        Args:
            did: DID.

        Returns:
            :obj:`DidDocument`: DID document or ``None`` if not found.
        """
        value = self.resolve_without_validation(did)
        if value is None:
            return None

        return self.validate_did_doc(did, value)

    def refresh_cache(self, did: str) -> None:
        """Refresh cached DID.

        Args:
            did: DID.
        """
        if self._cache is not None:
            self._refresh(self._cache, did)

    def _refresh(self, cache: 'DidBaseCache', did: str) -> bool:
        """Refresh an entry, or delete it if the DID does not exist, and tell whether the DID exists."""
        exists = True

        def get_doc() -> t.Optional[DidDocument]:
            nonlocal exists
            did_doc = self.resolve_no_cache(did)
            exists = did_doc is not None
            return did_doc

        cache.refresh(did, get_doc)
        if not exists:
            cache.delete(did)

        return exists

    def resolve(self, did: str, force_refresh: bool = False) -> t.Optional['DidDocument']:
        """Resolve DID.

        Note:
            A stale document is served when refreshing it fails. The refresh is retried after 30 seconds.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`DidDocument`: DID document or ``None`` if not found.
        """
        return run_flow(_resolve_flow(self, did, force_refresh))

    def ensure_resolve(self, did: str, force_refresh: bool = False) -> 'DidDocument':
        """Ensure DID is resolved.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`DidDocument`: DID document.

        Raises:
            :obj:`DidNotFoundError`: DID not find.
        """
        did_doc = self.resolve(did, force_refresh)
        if did_doc is None:
            raise DidNotFoundError(f'Unable to resolve DID {did}')

        return did_doc

    def resolve_atproto_data(self, did: str, force_refresh: bool = False) -> 'AtprotoData':
        """Resolve AT Protocol Data.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`AtprotoData`: AT Protocol data.

        Raises:
            :obj:`DidNotFoundError`: DID not find.
            :obj:`AtprotoDataParseError`: If the DID document is not an AT Protocol DID document.
        """
        did_doc = self.ensure_resolve(did, force_refresh)
        return ensure_atproto_document(did_doc)

    def resolve_atproto_key(self, did: str, force_refresh: bool = False) -> str:
        """Resolve AT Protocol signing key.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`str`: AT Protocol signing key.

        Raises:
            :obj:`DidNotFoundError`: DID not find.
            :obj:`AtprotoDataParseError`: If the DID document does not have an AT Protocol signing key.
        """
        if did.startswith(_DID_KEY_PREFIX):
            return did

        did_doc = self.ensure_resolve(did, force_refresh)
        return ensure_atproto_key(did_doc)


class AsyncBaseResolver(_BaseResolver, ABC):
    def __init__(self, cache: t.Optional['AsyncDidBaseCache'] = None) -> None:
        super().__init__()
        self._cache = cache

    @abstractmethod
    async def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        raise NotImplementedError

    async def resolve_no_cache(self, did: str) -> t.Optional['DidDocument']:
        """Resolve DID without a cache.

        Args:
            did: DID.

        Returns:
            :obj:`DidDocument`: DID document or ``None`` if not found.
        """
        value = await self.resolve_without_validation(did)
        if value is None:
            return None

        return self.validate_did_doc(did, value)

    async def refresh_cache(self, did: str) -> None:
        """Refresh cached DID.

        Args:
            did: DID.
        """
        if self._cache is not None:
            await self._refresh(self._cache, did)

    async def _refresh(self, cache: 'AsyncDidBaseCache', did: str) -> bool:
        """Refresh an entry, or delete it if the DID does not exist, and tell whether the DID exists."""
        exists = True

        async def get_doc() -> t.Optional[DidDocument]:
            nonlocal exists
            did_doc = await self.resolve_no_cache(did)
            exists = did_doc is not None
            return did_doc

        await cache.refresh(did, get_doc)
        if not exists:
            await cache.delete(did)

        return exists

    async def resolve(self, did: str, force_refresh: bool = False) -> t.Optional['DidDocument']:
        """Resolve DID.

        Note:
            A stale document is served when refreshing it fails. The refresh is retried after 30 seconds.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`DidDocument`: DID document or ``None`` if not found.
        """
        return await run_flow_async(_resolve_flow(self, did, force_refresh))

    async def ensure_resolve(self, did: str, force_refresh: bool = False) -> 'DidDocument':
        """Ensure DID is resolved.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`DidDocument`: DID document.

        Raises:
            :obj:`DidNotFoundError`: DID not find.
        """
        did_doc = await self.resolve(did, force_refresh)
        if did_doc is None:
            raise DidNotFoundError(f'Unable to resolve DID {did}')

        return did_doc

    async def resolve_atproto_data(self, did: str, force_refresh: bool = False) -> 'AtprotoData':
        """Resolve AT Protocol Data.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`AtprotoData`: AT Protocol data.

        Raises:
            :obj:`DidNotFoundError`: DID not find.
            :obj:`AtprotoDataParseError`: If the DID document is not an AT Protocol DID document.
        """
        did_doc = await self.ensure_resolve(did, force_refresh)
        return ensure_atproto_document(did_doc)

    async def resolve_atproto_key(self, did: str, force_refresh: bool = False) -> str:
        """Resolve AT Protocol signing key.

        Args:
            did: DID.
            force_refresh: Force refresh cache.

        Returns:
            :obj:`str`: AT Protocol signing key.

        Raises:
            :obj:`DidNotFoundError`: DID not find.
            :obj:`AtprotoDataParseError`: If the DID document does not have an AT Protocol signing key.
        """
        if did.startswith(_DID_KEY_PREFIX):
            return did

        did_doc = await self.ensure_resolve(did, force_refresh)
        return ensure_atproto_key(did_doc)
