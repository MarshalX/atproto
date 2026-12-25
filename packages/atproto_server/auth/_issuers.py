"""Lookup of the DID documents of token issuers, with limits on the requests that strangers can cause."""

import asyncio
import threading
import typing as t

import httpx
from atproto_core._effects import Flow, call
from atproto_core._locks import KeyedLocks
from atproto_core.exceptions import AtProtocolError
from atproto_identity.exceptions import DidPlcResolverError

from atproto_server.auth._authorization import bearer_error
from atproto_server.auth._bounded import Budget, ExpiringMap
from atproto_server.exceptions import RateLimitedError, UpstreamError, XrpcServerError

if t.TYPE_CHECKING:
    from atproto_core.did_doc import DidDocument
    from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver

_MAX_ENTRIES: t.Final = 10_000

_REFUSAL_TTL: t.Final = 30.0
_OUTAGE_TTL: t.Final = 5.0
_REFETCH_INTERVAL: t.Final = 60.0

_RESOLVER_ERRORS: t.Final = (AtProtocolError, httpx.HTTPError, asyncio.TimeoutError, OSError)
_NETWORK_ERRORS: t.Final = (httpx.HTTPError, asyncio.TimeoutError, OSError)
_TEMPORARY_STATUSES: t.Final = frozenset({408, 429})


def _is_outage(error: Exception) -> bool:
    """Tell whether the lookup may succeed later, as opposed to an identity that is not usable.

    The host of a did:web belongs to the caller, so its failure is a failure of the caller.
    """
    if not isinstance(error, DidPlcResolverError):
        return isinstance(error, _NETWORK_ERRORS)

    cause = error.__cause__
    if isinstance(cause, httpx.HTTPStatusError):
        status = cause.response.status_code
        return status >= 500 or status in _TEMPORARY_STATUSES

    return True


def _build_error(is_outage: bool) -> XrpcServerError:
    if is_outage:
        return UpstreamError('Could not reach the DID directory')

    return bearer_error('Could not resolve the DID of the issuer', 'DidResolutionFailed')


class Issuers:
    """DID documents of token issuers.

    Args:
        resolver: Resolver to use.
        lock_factory: :class:`threading.Lock`, or :class:`asyncio.Lock` with an asynchronous resolver.
        lookups_per_minute: Number of DIDs seen for the first time that may be resolved per minute.
        refetches_per_minute: Number of documents that may be fetched again per minute.
    """

    def __init__(
        self,
        resolver: t.Union['BaseResolver', 'AsyncBaseResolver'],
        lock_factory: t.Callable[[], t.Union[threading.Lock, asyncio.Lock]],
        lookups_per_minute: int,
        refetches_per_minute: int,
    ) -> None:
        self._resolver = resolver
        self._lock_factory = lock_factory
        self._lookups_per_minute = lookups_per_minute
        self._refetches_per_minute = refetches_per_minute
        self._locks: KeyedLocks[t.Union[threading.Lock, asyncio.Lock]] = KeyedLocks(lock_factory)

        self._lookups = Budget(lookups_per_minute)
        self._refetches = Budget(refetches_per_minute)

        self._known: ExpiringMap[bool] = ExpiringMap(_MAX_ENTRIES)
        self._failures: ExpiringMap[bool] = ExpiringMap(_MAX_ENTRIES)
        self._refetched: ExpiringMap[DidDocument] = ExpiringMap(_MAX_ENTRIES)

    def with_resolver(self, resolver: t.Union['BaseResolver', 'AsyncBaseResolver']) -> 'Issuers':
        """Get an empty copy that uses another resolver."""
        return Issuers(resolver, self._lock_factory, self._lookups_per_minute, self._refetches_per_minute)

    def get_flow(self, did: str) -> Flow['DidDocument']:
        """Get a document. Concurrent calls for one DID wait for the first of them."""
        return self._with_lock_flow(did, self._get_flow(did))

    def refetch_flow(self, did: str, current: 'DidDocument') -> Flow['DidDocument']:
        """Get a document past the caches, or the most recent known one when the limits do not allow it."""
        return self._with_lock_flow(did, self._refetch_flow(did, current))

    def _with_lock_flow(self, did: str, flow: Flow['DidDocument']) -> Flow['DidDocument']:
        lock = self._locks.enter(did)
        try:
            yield call(lock.acquire)
            try:
                return (yield from flow)
            finally:
                lock.release()
        finally:
            self._locks.leave(did)

    def _get_flow(self, did: str) -> Flow['DidDocument']:
        is_recent_outage = self._failures.get(did)
        if is_recent_outage is not None:
            raise _build_error(is_recent_outage)

        if self._known.get(did) is None and not self._lookups.spend():
            raise RateLimitedError('Too many unknown issuers', retry_after=1)

        try:
            document: DidDocument = yield call(self._resolver.ensure_resolve, did)
        except _RESOLVER_ERRORS as e:
            is_outage = _is_outage(e)
            self._failures.set(did, is_outage, _OUTAGE_TTL if is_outage else _REFUSAL_TTL)
            raise _build_error(is_outage) from e

        self._known.set(did, True)
        return document

    def _refetch_flow(self, did: str, current: 'DidDocument') -> Flow['DidDocument']:
        recent = self._refetched.get(did)
        if recent is not None:
            return recent

        if not self._refetches.spend():
            return current

        self._refetched.set(did, current, _REFETCH_INTERVAL)
        try:
            document: DidDocument = yield call(self._resolver.ensure_resolve, did, force_refresh=True)
        except _RESOLVER_ERRORS as e:
            raise _build_error(_is_outage(e)) from e

        self._refetched.set(did, document, _REFETCH_INTERVAL)
        return document
