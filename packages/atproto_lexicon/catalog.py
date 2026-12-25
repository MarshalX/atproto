"""Validation against lexicons from the network."""

import asyncio
import json
import logging
import threading
import time
import typing as t
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import dns.asyncresolver
import dns.resolver
import typing_extensions as te
from atproto_core._effects import Call, Flow, call, call_blocking, run_flow, run_flow_async
from atproto_core._guarded_transport import get_time_left, use_deadline
from atproto_core._locks import KeyedLocks
from atproto_core._safe_http import AsyncHttpClient, HttpClient
from atproto_core.nsid import validate_nsid
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache
from atproto_identity.resolver import AsyncIdResolver, IdResolver

from atproto_lexicon import models
from atproto_lexicon._data_model import TYPE_KEY
from atproto_lexicon._messages import shorten
from atproto_lexicon._resolution import LexiconResolver, parse_document
from atproto_lexicon.exceptions import (
    LexiconCompilationError,
    LexiconNotFoundError,
    LexiconParsingError,
    LexiconResolutionError,
    LexiconValidationError,
)
from atproto_lexicon.refs import get_referenced_nsids
from atproto_lexicon.stores import AsyncLexiconStore, LexiconStore, MemoryLexiconStore, ResolvedLexicon
from atproto_lexicon.validator import LexiconValidator

_DEFAULT_STALE_TTL: t.Final = 60 * 60
_DEFAULT_MAX_TTL: t.Final = 7 * 24 * 60 * 60
_DEFAULT_FAILURE_TTL: t.Final = 60
_DEFAULT_MAX_DEPTH: t.Final = 16
_DEFAULT_MAX_LEXICONS: t.Final = 128
_DEFAULT_TIMEOUT: t.Final = 30.0

_MAX_CACHED_VALIDATORS: t.Final = 1_000
_MAX_CACHED_ATTEMPTS: t.Final = 10_000
# sizes are in characters of JSON, which take 10 to 30 times as much memory after parsing
_MAX_TYPE_SIZE: t.Final = 1024 * 1024
_MAX_VALIDATORS_SIZE: t.Final = 8 * 1024 * 1024
_MAX_ATTEMPTS_SIZE: t.Final = 4 * 1024 * 1024
_MAX_STORE_SIZE: t.Final = 32 * 1024 * 1024
_MAX_REFRESH_THREADS: t.Final = 4
_ANY_NSID: t.Final = '*'

_logger = logging.getLogger(__name__)

T = t.TypeVar('T')
ErrorT = t.TypeVar('ErrorT', bound=LexiconNotFoundError)

_Attempt: te.TypeAlias = t.Union[ResolvedLexicon, LexiconResolutionError]
LockT = t.TypeVar('LockT', threading.Lock, asyncio.Lock)

#: ``valid``: the record matches its lexicon. ``unknown``: it was not checked.
ValidationStatus: te.TypeAlias = t.Literal['valid', 'unknown']


@dataclass(frozen=True)
class _CacheEntry(t.Generic[T]):
    value: T
    expires_at: float
    size: int


class _ExpiringCache(t.Generic[T]):
    """Thread-safe cache that evicts the least recently used entries.

    Args:
        max_entries: Number of entries to keep.
        max_size: Limit of the sum of the sizes that the entries were added with.
    """

    def __init__(self, max_entries: int, max_size: int) -> None:
        self._max_entries = max_entries
        self._max_size = max_size
        self._size = 0
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, _CacheEntry[T]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, key: str) -> t.Optional[T]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None

            if time.time() >= entry.expires_at:
                self._remove(key)
                return None

            self._entries.move_to_end(key)
            return entry.value

    def set(self, key: str, value: T, expires_at: float, size: int) -> None:
        with self._lock:
            now = time.time()
            outdated = [name for name, entry in self._entries.items() if name == key or now >= entry.expires_at]
            for name in outdated:
                self._remove(name)

            self._entries[key] = _CacheEntry(value, expires_at, size)
            self._size += size
            while len(self._entries) > self._max_entries or self._size > self._max_size:
                self._remove(next(iter(self._entries)))

    def _remove(self, key: str) -> None:
        self._size -= self._entries.pop(key).size


@dataclass(frozen=True)
class _Bundle:
    """A lexicon with everything that it refers to, compiled."""

    lexicons: t.Tuple[ResolvedLexicon, ...]
    validator: LexiconValidator
    size: int
    refresh_at: float
    expires_at: float


@dataclass(frozen=True)
class _ParsedLexicon:
    document: models.LexiconDoc
    references: t.Set[str]
    size: int


def _copy_error(error: ErrorT) -> ErrorT:
    """Get the same error without its traceback, which would keep the frames of the first caller alive."""
    copy: ErrorT = type(error)(*error.args)
    return copy


class _LexiconCatalogBase(t.Generic[LockT]):
    def __init__(
        self,
        resolver: LexiconResolver,
        store: t.Union[LexiconStore, AsyncLexiconStore, None],
        lock_factory: t.Callable[[], LockT],
        *,
        allow: t.Optional[t.Iterable[str]],
        pinned: bool,
        stale_ttl: float,
        max_ttl: float,
        failure_ttl: float,
        max_depth: int,
        max_lexicons: int,
        timeout: float,
        allow_legacy_blobs: bool,
    ) -> None:
        if stale_ttl > max_ttl:
            raise ValueError('stale_ttl must not be greater than max_ttl')

        self._resolver = resolver
        self._store = MemoryLexiconStore(max_size=_MAX_STORE_SIZE) if store is None else store
        self._allow = None if allow is None else _check_patterns(allow)
        self._pinned = pinned
        self._stale_ttl = stale_ttl
        self._max_ttl = max_ttl
        self._failure_ttl = failure_ttl
        self._max_depth = max_depth
        self._max_lexicons = max_lexicons
        self._timeout = timeout
        self._allow_legacy_blobs = allow_legacy_blobs

        self._locks: KeyedLocks[LockT] = KeyedLocks(lock_factory)
        self._attempts: _ExpiringCache[_Attempt] = _ExpiringCache(_MAX_CACHED_ATTEMPTS, _MAX_ATTEMPTS_SIZE)
        self._failures: _ExpiringCache[LexiconNotFoundError] = _ExpiringCache(_MAX_CACHED_ATTEMPTS, _MAX_ATTEMPTS_SIZE)
        self._bundles: _ExpiringCache[_Bundle] = _ExpiringCache(_MAX_CACHED_VALIDATORS, _MAX_VALIDATORS_SIZE)
        self._refresh_guard = threading.Lock()
        self._is_closed = False

    def _start_refresh(self, nsid: str) -> None:
        raise NotImplementedError

    def _validate_record_flow(
        self, record: object, rkey: t.Optional[str], validate: t.Optional[bool]
    ) -> Flow[ValidationStatus]:
        if validate is False:
            return 'unknown'

        nsid = _get_record_type(record)
        try:
            bundle = yield from self._get_bundle_flow(nsid)
        except LexiconNotFoundError:
            if validate:
                raise
            return 'unknown'

        try:
            bundle.validator.validate_record(record, rkey=rkey)
        except LexiconNotFoundError as e:
            raise LexiconValidationError('the lexicon does not describe a record', f'record/{TYPE_KEY}') from e

        return 'valid'

    def _resolve_flow(self, nsid: str) -> Flow[t.List[ResolvedLexicon]]:
        bundle = yield from self._get_bundle_flow(nsid)
        return list(bundle.lexicons)

    def _resolve_one_flow(self, nsid: str) -> Flow[ResolvedLexicon]:
        self._ensure_allowed(nsid)
        with use_deadline(time.monotonic() + self._timeout):
            lexicon, _ = yield from self._get_lexicon_flow(nsid, self._stale_ttl)

        return lexicon

    def _ensure_allowed(self, nsid: str) -> None:
        if self._allow is not None and not any(_matches(pattern, nsid) for pattern in self._allow):
            raise LexiconNotFoundError(f'Lexicon {nsid} is not allowed')

    def _get_bundle_flow(self, nsid: str) -> Flow[_Bundle]:
        self._ensure_allowed(nsid)
        bundle = self._bundles.get(nsid)
        if bundle is None:
            bundle = yield from self._load_flow(nsid)

        if self._claim_refresh(nsid, bundle):
            yield call(self._start_refresh, nsid)

        return bundle

    def _load_flow(self, nsid: str) -> Flow[_Bundle]:
        failure = self._failures.get(nsid)
        if failure is not None:
            raise _copy_error(failure)

        try:
            bundle = yield from self._build_flow(nsid, max_age=self._max_ttl)
        except LexiconNotFoundError as e:
            self._failures.set(nsid, _copy_error(e), time.time() + self._failure_ttl, len(str(e)))
            raise

        self._bundles.set(nsid, bundle, bundle.expires_at, bundle.size)
        return bundle

    def _claim_refresh(self, nsid: str, bundle: _Bundle) -> bool:
        """Tell whether the caller must start a refresh. Only one caller is told so."""
        now = time.time()
        if self._is_closed or now < bundle.refresh_at:
            return False

        with self._refresh_guard:
            if self._bundles.get(nsid) is not bundle:
                return False

            claimed = replace(bundle, refresh_at=now + self._failure_ttl)
            self._bundles.set(nsid, claimed, bundle.expires_at, bundle.size)
            return True

    def _refresh_flow(self, nsid: str) -> Flow[None]:
        try:
            bundle = yield from self._build_flow(nsid, max_age=self._stale_ttl)
        except LexiconNotFoundError as e:
            _logger.warning('Keeping the stale lexicon %s: %s', nsid, e)
            return
        except Exception:
            _logger.exception('Refresh of lexicon %s failed', nsid)
            return

        refresh_at = max(bundle.refresh_at, time.time() + self._failure_ttl)
        self._bundles.set(nsid, replace(bundle, refresh_at=refresh_at), bundle.expires_at, bundle.size)

    def _build_flow(self, root: str, max_age: float) -> Flow[_Bundle]:
        with use_deadline(time.monotonic() + self._timeout):
            return (yield from self._collect_flow(root, max_age))

    def _collect_flow(self, root: str, max_age: float) -> Flow[_Bundle]:
        """Collect a lexicon and its references level by level. Nothing is stored unless all of them compile."""
        lexicons: t.Dict[str, ResolvedLexicon] = {}
        documents: t.List[models.LexiconDoc] = []
        fetched: t.List[ResolvedLexicon] = []
        size = 0

        level = [root]
        for _ in range(self._max_depth + 1):
            if len(lexicons) + len(level) > self._max_lexicons:
                raise LexiconResolutionError(f'Lexicon {root} needs more than {self._max_lexicons} lexicons')

            references: t.Set[str] = set()
            for nsid in level:
                if get_time_left(self._timeout) <= 0:
                    raise LexiconResolutionError(f'Lexicon {root} takes too long to resolve')

                lexicon, is_new = yield from self._get_lexicon_flow(nsid, max_age)
                parsed: _ParsedLexicon = yield call_blocking(_parse, lexicon)
                size += parsed.size
                if size > _MAX_TYPE_SIZE:
                    raise LexiconResolutionError(f'Lexicon {root} needs lexicons of more than {_MAX_TYPE_SIZE} bytes')

                lexicons[nsid] = lexicon
                documents.append(parsed.document)
                references |= parsed.references
                if is_new:
                    fetched.append(lexicon)

            level = sorted(references - lexicons.keys())
            if not level:
                break
        else:
            raise LexiconResolutionError(f'References of lexicon {root} are deeper than {self._max_depth} levels')

        bundle: _Bundle = yield call_blocking(self._compile, root, tuple(lexicons.values()), documents, size)
        for lexicon in fetched:
            yield self._call_store(self._store.set, lexicon)

        return bundle

    def _compile(
        self, root: str, lexicons: t.Tuple[ResolvedLexicon, ...], documents: t.List[models.LexiconDoc], size: int
    ) -> _Bundle:
        try:
            validator = LexiconValidator(documents, allow_legacy_blobs=self._allow_legacy_blobs)
        except LexiconCompilationError as e:
            raise LexiconResolutionError(f'Can not compile lexicon {root}: {e}') from e

        if self._pinned:
            return _Bundle(lexicons, validator, size, refresh_at=float('inf'), expires_at=float('inf'))

        oldest = min(lexicon.fetched_at for lexicon in lexicons)
        return _Bundle(
            lexicons, validator, size, refresh_at=oldest + self._stale_ttl, expires_at=oldest + self._max_ttl
        )

    def _get_lexicon_flow(self, nsid: str, max_age: float) -> Flow[t.Tuple[ResolvedLexicon, bool]]:
        """Get a lexicon from the store or the network, and whether it came from the network."""
        stored: t.Optional[ResolvedLexicon] = yield self._call_store(self._store.get, nsid)
        if self._pinned:
            if stored is None:
                raise LexiconNotFoundError(shorten(f'Lexicon {nsid} is not in the store'))
            return stored, False

        age = float('inf') if stored is None else time.time() - stored.fetched_at
        if stored is not None and age < max_age:
            return stored, False

        try:
            return (yield from self._fetch_flow(nsid)), True
        except LexiconResolutionError:
            if stored is None or age >= self._max_ttl:
                raise
            return stored, False

    def _fetch_flow(self, nsid: str) -> Flow[ResolvedLexicon]:
        lock = self._locks.enter(nsid)
        try:
            yield call(lock.acquire)
            try:
                attempt = self._attempts.get(nsid)
                if attempt is None:
                    attempt = yield from self._attempt_flow(nsid)
            finally:
                lock.release()
        finally:
            self._locks.leave(nsid)

        if isinstance(attempt, LexiconResolutionError):
            raise _copy_error(attempt)

        return attempt

    def _attempt_flow(self, nsid: str) -> Flow[_Attempt]:
        attempt: _Attempt
        try:
            attempt = yield from self._resolver.resolve_flow(nsid)
            size: int = yield call_blocking(_get_size, attempt)
            ttl = min(self._failure_ttl, self._stale_ttl)
        except LexiconResolutionError as e:
            attempt = _copy_error(e)
            size = len(str(e))
            ttl = self._failure_ttl
            # another lexicon used up the time, so this failure says nothing about this one
            if get_time_left(self._timeout) <= 0:
                return attempt

        self._attempts.set(nsid, attempt, time.time() + ttl, size)
        return attempt

    def _call_store(self, func: t.Callable[..., t.Any], *args: t.Any) -> Call:
        return Call(func, args, blocking=isinstance(self._store, LexiconStore))


class LexiconCatalog(_LexiconCatalogBase[threading.Lock]):
    """Validates records of any type by resolving their lexicons from the network. Thread-safe.

    A lexicon counts only with a proof that the authority of its NSID published it. It is used without a request
    for ``stale_ttl`` seconds, and after that while it is refreshed in the background, up to ``max_ttl`` seconds.

    Warning:
        Record types come from strangers and cause requests to hosts of their choice. Only public addresses are
        connected to, unless a proxy from the environment does it. Set ``allow`` if the types are known in advance.

    Example:
        >>> catalog = LexiconCatalog(store=SQLiteLexiconStore('lexicons.db'), allow=['com.example.*'])
        >>> catalog.validate_record({'$type': 'com.example.note', 'text': 'hi'})
        'valid'

    Args:
        store: Where to keep lexicons. Defaults to about 32 MiB in the memory of the process, which is several times
            the size of all lexicons known in 2026. The least recently used ones are dropped first.
        allow: Types that may be resolved: NSIDs, or prefixes such as ``com.example.*``. Everything by default.
            Lexicons that an allowed one refers to are always resolved.
        pinned: Use only what the store has, whatever its age, and never the network.
        stale_ttl: Age in seconds after which a lexicon is refreshed.
        max_ttl: Age in seconds after which a lexicon is not used.
        failure_ttl: Seconds to wait before the next attempt after a failure.
        max_depth: Number of references to follow from the type to the farthest lexicon.
        max_lexicons: Number of lexicons that one type may need, itself included.
        timeout: Seconds for the resolution of one type with all lexicons that it needs.
        id_resolver: Identity resolver. The default one caches DID documents in memory.
        allow_legacy_blobs: See :class:`atproto_lexicon.validator.LexiconValidator`.
        allow_localhost: Allow HTTP and ``localhost`` for a PDS and ``did:web``. For development.
        allow_private_network: Allow a PDS and ``did:web`` hosts of a private network.

    Raises:
        :class:`TypeError`: ``allow`` is a string.
        :class:`ValueError`: A pattern in ``allow`` is malformed, or ``stale_ttl`` is greater than ``max_ttl``.
    """

    def __init__(
        self,
        *,
        store: t.Optional[LexiconStore] = None,
        allow: t.Optional[t.Iterable[str]] = None,
        pinned: bool = False,
        stale_ttl: float = _DEFAULT_STALE_TTL,
        max_ttl: float = _DEFAULT_MAX_TTL,
        failure_ttl: float = _DEFAULT_FAILURE_TTL,
        max_depth: int = _DEFAULT_MAX_DEPTH,
        max_lexicons: int = _DEFAULT_MAX_LEXICONS,
        timeout: float = _DEFAULT_TIMEOUT,
        id_resolver: t.Optional[IdResolver] = None,
        allow_legacy_blobs: bool = False,
        allow_localhost: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        if id_resolver is None:
            id_resolver = IdResolver(
                cache=DidInMemoryCache(), allow_localhost=allow_localhost, allow_private_network=allow_private_network
            )

        self._http = HttpClient(allow_http=allow_localhost, allow_private_network=allow_private_network)
        self._executor = ThreadPoolExecutor(_MAX_REFRESH_THREADS, thread_name_prefix='lexicon-refresh')
        super().__init__(
            LexiconResolver(id_resolver, self._http, dns.resolver),
            store,
            threading.Lock,
            allow=allow,
            pinned=pinned,
            stale_ttl=stale_ttl,
            max_ttl=max_ttl,
            failure_ttl=failure_ttl,
            max_depth=max_depth,
            max_lexicons=max_lexicons,
            timeout=timeout,
            allow_legacy_blobs=allow_legacy_blobs,
        )

    def validate_record(
        self, record: object, *, rkey: t.Optional[str] = None, validate: t.Optional[bool] = None
    ) -> ValidationStatus:
        """Check a record against the lexicon named by its ``$type``.

        Args:
            record: Record to check.
            rkey: Record key to check against the key type of the lexicon.
            validate: As in ``com.atproto.repo.createRecord``. :obj:`True` requires the lexicon, :obj:`False`
                skips the check, :obj:`None` checks the record if its lexicon can be resolved.

        Returns:
            :obj:`str`: ``valid``, or ``unknown`` if the record was not checked.

        Raises:
            :class:`LexiconValidationError`: The record or its key is not valid.
            :class:`LexiconNotFoundError`: The lexicon is required and is not available.
        """
        return run_flow(self._validate_record_flow(record, rkey, validate))

    def resolve(self, nsid: str) -> t.List[ResolvedLexicon]:
        """Get a lexicon and every lexicon that it needs, the requested one first.

        Raises:
            :class:`LexiconNotFoundError`: One of them is not available.
        """
        return run_flow(self._resolve_flow(nsid))

    def resolve_one(self, nsid: str) -> ResolvedLexicon:
        """Get a lexicon without those that it refers to. It is not checked against them, and so not stored.

        Raises:
            :class:`LexiconNotPublishedError`: The authority of the NSID publishes no such lexicon.
            :class:`LexiconNotFoundError`: The lexicon is not available.
        """
        return run_flow(self._resolve_one_flow(nsid))

    def close(self) -> None:
        """Wait for running refreshes and close the connections."""
        with self._refresh_guard:
            self._is_closed = True

        self._executor.shutdown()
        self._http.close()

    @te.override
    def _start_refresh(self, nsid: str) -> None:
        with self._refresh_guard:
            if not self._is_closed:
                self._executor.submit(lambda: run_flow(self._refresh_flow(nsid)))


class AsyncLexiconCatalog(_LexiconCatalogBase[asyncio.Lock]):
    """Asynchronous counterpart of :class:`LexiconCatalog`, with the same arguments.

    A synchronous store is used from a thread.

    Example:
        >>> catalog = AsyncLexiconCatalog(store=SQLiteLexiconStore('lexicons.db'), allow=['com.example.*'])
        >>> await catalog.validate_record({'$type': 'com.example.note', 'text': 'hi'})
        'valid'
    """

    def __init__(
        self,
        *,
        store: t.Union[LexiconStore, AsyncLexiconStore, None] = None,
        allow: t.Optional[t.Iterable[str]] = None,
        pinned: bool = False,
        stale_ttl: float = _DEFAULT_STALE_TTL,
        max_ttl: float = _DEFAULT_MAX_TTL,
        failure_ttl: float = _DEFAULT_FAILURE_TTL,
        max_depth: int = _DEFAULT_MAX_DEPTH,
        max_lexicons: int = _DEFAULT_MAX_LEXICONS,
        timeout: float = _DEFAULT_TIMEOUT,
        id_resolver: t.Optional[AsyncIdResolver] = None,
        allow_legacy_blobs: bool = False,
        allow_localhost: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        if id_resolver is None:
            id_resolver = AsyncIdResolver(
                cache=AsyncDidInMemoryCache(),
                allow_localhost=allow_localhost,
                allow_private_network=allow_private_network,
            )

        self._http = AsyncHttpClient(allow_http=allow_localhost, allow_private_network=allow_private_network)
        self._refreshes: t.Set[asyncio.Task[None]] = set()
        super().__init__(
            LexiconResolver(id_resolver, self._http, dns.asyncresolver),
            store,
            asyncio.Lock,
            allow=allow,
            pinned=pinned,
            stale_ttl=stale_ttl,
            max_ttl=max_ttl,
            failure_ttl=failure_ttl,
            max_depth=max_depth,
            max_lexicons=max_lexicons,
            timeout=timeout,
            allow_legacy_blobs=allow_legacy_blobs,
        )

    async def validate_record(
        self, record: object, *, rkey: t.Optional[str] = None, validate: t.Optional[bool] = None
    ) -> ValidationStatus:
        """Check a record against the lexicon named by its ``$type``.

        Args:
            record: Record to check.
            rkey: Record key to check against the key type of the lexicon.
            validate: As in ``com.atproto.repo.createRecord``. :obj:`True` requires the lexicon, :obj:`False`
                skips the check, :obj:`None` checks the record if its lexicon can be resolved.

        Returns:
            :obj:`str`: ``valid``, or ``unknown`` if the record was not checked.

        Raises:
            :class:`LexiconValidationError`: The record or its key is not valid.
            :class:`LexiconNotFoundError`: The lexicon is required and is not available.
        """
        return await run_flow_async(self._validate_record_flow(record, rkey, validate))

    async def resolve(self, nsid: str) -> t.List[ResolvedLexicon]:
        """Get a lexicon and every lexicon that it needs, the requested one first.

        Raises:
            :class:`LexiconNotFoundError`: One of them is not available.
        """
        return await run_flow_async(self._resolve_flow(nsid))

    async def resolve_one(self, nsid: str) -> ResolvedLexicon:
        """Get a lexicon without those that it refers to. It is not checked against them, and so not stored.

        Raises:
            :class:`LexiconNotPublishedError`: The authority of the NSID publishes no such lexicon.
            :class:`LexiconNotFoundError`: The lexicon is not available.
        """
        return await run_flow_async(self._resolve_one_flow(nsid))

    async def close(self) -> None:
        """Wait for running refreshes and close the connections."""
        self._is_closed = True
        await asyncio.gather(*self._refreshes)
        await self._http.close()

    @te.override
    def _start_refresh(self, nsid: str) -> None:
        if self._is_closed:
            return

        refresh = asyncio.create_task(run_flow_async(self._refresh_flow(nsid)))
        # the event loop keeps only a weak reference to a task
        self._refreshes.add(refresh)
        refresh.add_done_callback(self._refreshes.discard)


def _get_record_type(record: object) -> str:
    nsid = record.get(TYPE_KEY) if isinstance(record, dict) else None
    if not isinstance(nsid, str):
        raise LexiconValidationError(f'expected an object with a string {TYPE_KEY}', 'record')
    if not validate_nsid(nsid, soft_fail=True):
        raise LexiconValidationError('expected an NSID', f'record/{TYPE_KEY}')

    return nsid


def _parse(lexicon: ResolvedLexicon) -> _ParsedLexicon:
    try:
        document = parse_document(lexicon.nsid, lexicon.document)
    except LexiconParsingError as e:
        raise LexiconResolutionError(f'Can not parse lexicon {lexicon.nsid}: {e}') from e

    return _ParsedLexicon(document, get_referenced_nsids(document), _get_size(lexicon))


def _get_size(lexicon: ResolvedLexicon) -> int:
    return len(json.dumps(lexicon.document))


def _check_patterns(patterns: t.Iterable[str]) -> t.FrozenSet[str]:
    if isinstance(patterns, str):
        raise TypeError('`allow` must be a list of patterns, not a string')

    checked = frozenset(patterns)
    for pattern in checked:
        # any name in place of the asterisk makes an NSID of a valid pattern
        example = f'{pattern[:-1]}example.name' if pattern.endswith('.*') else pattern
        if pattern != _ANY_NSID and not validate_nsid(example, soft_fail=True):
            raise ValueError(f'Not an NSID or a prefix with an asterisk: {pattern!r}')

    return checked


def _matches(pattern: str, nsid: str) -> bool:
    if pattern.endswith(_ANY_NSID):
        return nsid.startswith(pattern[:-1])

    return nsid == pattern
