import copy
import inspect
import pickle
import sys
import threading
import typing as t
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
import typing_extensions as te
from atproto_core.did_doc import DidDocument
from atproto_identity.cache import in_memory_cache
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache

if t.TYPE_CHECKING:
    from atproto_identity.cache.models import CachedDid, CachedDidResult

_WORKERS = 8


class _LockedLruCache(DidInMemoryCache):
    """LRU subclass with its own lock and limit."""

    def __init__(self, max_entries: int, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(*args, **kwargs)
        self._cache: OrderedDict[str, CachedDid] = OrderedDict()
        self._max_entries = max_entries
        self._lock = threading.Lock()

    @te.override
    def set(self, did: str, document: DidDocument) -> None:
        with self._lock:
            super().set(did, document)
            self._cache.move_to_end(did)
            while len(self._cache) > self._max_entries:
                self._cache.popitem(last=False)

    @te.override
    def get(self, did: str) -> t.Optional['CachedDidResult']:
        with self._lock:
            if did in self._cache:
                self._cache.move_to_end(did)
            return super().get(did)

    @te.override
    def delete(self, did: str) -> None:
        with self._lock:
            self._cache.pop(did, None)

    @te.override
    def clear(self) -> None:
        with self._lock:
            super().clear()


_each_cache_class = pytest.mark.parametrize(
    'cache_class', [DidInMemoryCache, AsyncDidInMemoryCache], ids=['sync', 'async']
)
_CacheClass = t.Union[t.Type[DidInMemoryCache], t.Type[AsyncDidInMemoryCache]]

_CacheT = t.TypeVar('_CacheT')


def _pickle_copy(cache: _CacheT) -> _CacheT:
    copied: _CacheT = pickle.loads(pickle.dumps(cache))  # noqa: S301
    return copied


async def _get(cache: t.Union[DidInMemoryCache, AsyncDidInMemoryCache], did: str) -> t.Optional['CachedDidResult']:
    result = cache.get(did)
    return await result if inspect.isawaitable(result) else result


async def _set(cache: t.Union[DidInMemoryCache, AsyncDidInMemoryCache], did: str, document: DidDocument) -> None:
    result = cache.set(did, document)
    if inspect.isawaitable(result):
        await result


def _doc(did: str) -> DidDocument:
    return DidDocument.from_dict({'id': did})


def _fill(cache: DidInMemoryCache, *dids: str) -> None:
    for did in dids:
        cache.set(did, _doc(did))


def _cached(cache: DidInMemoryCache, *dids: str) -> t.List[str]:
    return [did for did in dids if cache.get(did)]


@pytest.fixture
def fast_thread_switching() -> t.Iterator[None]:
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    yield
    sys.setswitchinterval(interval)


def test_evicts_oldest_entries_first() -> None:
    cache = DidInMemoryCache(max_entries=2)
    _fill(cache, 'did:a', 'did:b', 'did:c', 'did:d')

    assert _cached(cache, 'did:a', 'did:b', 'did:c', 'did:d') == ['did:c', 'did:d']


def test_get_refreshes_recency() -> None:
    cache = DidInMemoryCache(max_entries=2)
    _fill(cache, 'did:a', 'did:b')

    cache.get('did:a')
    _fill(cache, 'did:c')

    assert _cached(cache, 'did:a', 'did:b', 'did:c') == ['did:a', 'did:c']


def test_set_and_refresh_of_cached_did_refresh_recency() -> None:
    cache = DidInMemoryCache(max_entries=3)
    _fill(cache, 'did:a', 'did:b', 'did:c')

    cache.set('did:a', _doc('did:a'))
    cache.refresh('did:b', lambda: _doc('did:b'))
    _fill(cache, 'did:d')

    assert _cached(cache, 'did:a', 'did:b', 'did:c', 'did:d') == ['did:a', 'did:b', 'did:d']


def test_delete_frees_a_slot() -> None:
    cache = DidInMemoryCache(max_entries=2)
    _fill(cache, 'did:a', 'did:b')

    cache.delete('did:b')
    cache.delete('did:unknown')
    _fill(cache, 'did:c')

    assert _cached(cache, 'did:a', 'did:b', 'did:c') == ['did:a', 'did:c']


def test_clear_removes_all_entries() -> None:
    cache = DidInMemoryCache(max_entries=2)
    _fill(cache, 'did:a', 'did:b')

    cache.clear()
    assert _cached(cache, 'did:a', 'did:b') == []

    _fill(cache, 'did:c', 'did:d')
    assert _cached(cache, 'did:c', 'did:d') == ['did:c', 'did:d']


def test_subclass_with_its_own_lock_and_limit() -> None:
    cache = _LockedLruCache(2)
    _fill(cache, 'did:a', 'did:b')

    cache.get('did:a')
    cache.refresh('did:c', lambda: _doc('did:c'))
    assert _cached(cache, 'did:a', 'did:b', 'did:c') == ['did:a', 'did:c']

    cache.clear()
    assert _cached(cache, 'did:a', 'did:c') == []


@pytest.mark.parametrize('max_entries', [0, -1])
def test_rejects_limit_below_one(max_entries: int) -> None:
    with pytest.raises(ValueError, match='max_entries'):
        DidInMemoryCache(max_entries=max_entries)

    with pytest.raises(ValueError, match='max_entries'):
        AsyncDidInMemoryCache(max_entries=max_entries)


@pytest.mark.asyncio
@_each_cache_class
async def test_default_limit(cache_class: _CacheClass) -> None:
    cache = cache_class()
    document = _doc('did:any')

    for i in range(10_000):
        await _set(cache, f'did:{i}', document)
    await _set(cache, 'did:last', document)

    assert await _get(cache, 'did:0') is None
    assert await _get(cache, 'did:1') is not None
    assert await _get(cache, 'did:last') is not None


@pytest.mark.asyncio
@_each_cache_class
@pytest.mark.parametrize(
    ('age', 'stale', 'expired'), [(5, False, False), (15, True, False), (25, True, True)], ids=['fresh', 'stale', 'old']
)
async def test_ttl_flags(
    monkeypatch: pytest.MonkeyPatch, cache_class: _CacheClass, age: int, stale: bool, expired: bool
) -> None:
    cached_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    cache = cache_class(10, 20)

    monkeypatch.setattr(in_memory_cache, '_datetime_now', lambda: cached_at)
    await _set(cache, 'did:a', _doc('did:a'))

    monkeypatch.setattr(in_memory_cache, '_datetime_now', lambda: cached_at + timedelta(seconds=age))
    result = await _get(cache, 'did:a')

    assert result is not None
    assert (result.updated_at, result.stale, result.expired) == (cached_at, stale, expired)


@pytest.mark.usefixtures('fast_thread_switching')
def test_concurrent_use() -> None:
    max_entries = 4
    cache = DidInMemoryCache(max_entries=max_entries)
    documents = {did: _doc(did) for did in (f'did:{i}' for i in range(max_entries * 2))}
    barrier = threading.Barrier(_WORKERS)

    def use_cache(worker: int) -> None:
        barrier.wait()
        for i in range(200):
            for did, document in documents.items():
                result = cache.get(did)
                assert result is None or result.document is document
                cache.set(did, document)

            if i % 10 == worker:
                cache.delete('did:0')
            if i % 100 == worker:
                cache.clear()

    with ThreadPoolExecutor(_WORKERS) as executor:
        list(executor.map(use_cache, range(_WORKERS)))

    for did, document in documents.items():
        cache.set(did, document)

    assert _cached(cache, *documents) == list(documents)[-max_entries:]


@pytest.mark.parametrize(
    'copy_cache',
    [copy.copy, copy.deepcopy, _pickle_copy],
    ids=['copy', 'deep', 'pickle'],
)
def test_copied_cache_is_independent(copy_cache: t.Callable[[DidInMemoryCache], DidInMemoryCache]) -> None:
    cache = DidInMemoryCache(10, 20, max_entries=2)
    _fill(cache, 'did:a', 'did:b')

    copied = copy_cache(cache)
    _fill(copied, 'did:c')

    assert (copied.stale_ttl, copied.max_ttl) == (10, 20)
    assert _cached(copied, 'did:a', 'did:b', 'did:c') == ['did:b', 'did:c']
    assert _cached(cache, 'did:a', 'did:b', 'did:c') == ['did:a', 'did:b']


@pytest.mark.asyncio
@pytest.mark.parametrize('copy_cache', [copy.deepcopy, _pickle_copy], ids=['deep', 'pickle'])
async def test_async_cache_can_be_copied(
    copy_cache: t.Callable[[AsyncDidInMemoryCache], AsyncDidInMemoryCache],
) -> None:
    cache = AsyncDidInMemoryCache()
    await cache.set('did:a', _doc('did:a'))

    copied = copy_cache(cache)
    await copied.clear()

    assert await copied.get('did:a') is None
    assert await cache.get('did:a') is not None


@pytest.mark.asyncio
async def test_async_cache_evicts_least_recently_used() -> None:
    cache = AsyncDidInMemoryCache(max_entries=2)

    await cache.set('did:a', _doc('did:a'))
    await cache.set('did:b', _doc('did:b'))
    await cache.get('did:a')
    await cache.set('did:c', _doc('did:c'))

    assert await cache.get('did:b') is None
    assert await cache.get('did:a') is not None

    await cache.delete('did:a')
    assert await cache.get('did:a') is None

    await cache.clear()
    assert await cache.get('did:c') is None
