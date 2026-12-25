import asyncio
import inspect
import sqlite3
import sys
import threading
import typing as t
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest
from atproto_repo.sync import AsyncRedisSyncState, MemorySyncState, RedisSyncState, RepoState, SQLiteSyncState
from atproto_repo.sync._threaded import _ThreadedState

from .fake_redis import AsyncFakeRedis, FakeRedis
from .repo_builder import DID

_OTHER = 'did:web:example.com'
_STATE = RepoState(DID, '3kaaaaaaaaa22', 'bafyroot')

Store = t.Any


def _call(store: Store, method: str, *args: t.Any) -> t.Any:
    function = getattr(store, method)
    return asyncio.run(function(*args)) if inspect.iscoroutinefunction(function) else function(*args)


def _make_emulated_redis() -> t.Any:
    fakeredis: t.Any = pytest.importorskip('fakeredis', reason='it runs the script, which the stand-in does not')
    return fakeredis.FakeRedis()


@pytest.fixture(params=['memory', 'sqlite', 'threaded-sqlite', 'redis', 'redis-decoded', 'async-redis', 'redis-script'])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Store:
    stores: t.Dict[str, t.Callable[[], Store]] = {
        'memory': MemorySyncState,
        'sqlite': lambda: SQLiteSyncState(tmp_path / 'sync.db'),
        'threaded-sqlite': lambda: _ThreadedState(SQLiteSyncState(tmp_path / 'sync.db')),
        'redis': lambda: RedisSyncState(FakeRedis()),
        'redis-decoded': lambda: RedisSyncState(FakeRedis(decode_responses=True)),
        'async-redis': lambda: AsyncRedisSyncState(AsyncFakeRedis(FakeRedis())),
        'redis-script': lambda: RedisSyncState(_make_emulated_redis()),
    }
    return stores[request.param]()


def test_every_field_of_the_state_is_kept(store: Store) -> None:
    state = RepoState(DID, '3kaaaaaaaaa22', 'bafyroot', False, 'takendown', 3, 1234.5, 'failed "twice"', 'host')

    assert _call(store, 'get', DID) is None
    _call(store, 'save', state, {})
    _call(store, 'save', RepoState(_OTHER), {})

    assert _call(store, 'get', DID) == state
    assert _call(store, 'get', _OTHER) == RepoState(_OTHER)


def test_records_are_changed_by_path(store: Store) -> None:
    _call(store, 'save', _STATE, {'a.b.c/1': 'cid1', 'a.b.c/2': 'cid2'})
    _call(store, 'save', _STATE, {'a.b.c/1': None, 'a.b.c/2': 'cid3', 'a.b.c/4': 'cid4', 'a.b.c/5': None})
    _call(store, 'save', RepoState(_OTHER), {'a.b.c/1': 'other'})

    assert _call(store, 'get_records', DID) == {'a.b.c/2': 'cid3', 'a.b.c/4': 'cid4'}
    assert _call(store, 'get_records', _OTHER) == {'a.b.c/1': 'other'}
    assert _call(store, 'get_records', 'did:web:unknown.test') == {}


def test_due_repositories_come_in_order(store: Store) -> None:
    def save(name: str, **fields: t.Any) -> None:
        _call(store, 'save', replace(RepoState(f'did:web:{name}'), **fields), {})

    save('late', synchronized=False, retry_at=30.0)
    save('early', synchronized=False, retry_at=10.0)
    save('future', synchronized=False, retry_at=99.0)
    save('inactive', synchronized=False, inactive='deleted')
    save('fine')

    assert _call(store, 'get_due', 50.0, 10) == ['did:web:early', 'did:web:late']
    assert _call(store, 'get_due', 50.0, 1) == ['did:web:early']

    save('early')
    assert _call(store, 'get_due', 50.0, 10) == ['did:web:late']


def test_waiting_repositories_are_counted_by_reason(store: Store) -> None:
    def save(name: str, **fields: t.Any) -> None:
        _call(store, 'save', replace(RepoState(f'did:web:{name}'), **fields), {})

    assert _call(store, 'count_waiting') == {}

    save('a', synchronized=False, reason='gap')
    save('b', synchronized=False, reason='gap', retry_at=1e12)
    save('c', synchronized=False, reason='key')
    save('inactive', synchronized=False, reason='gap', inactive='deleted')
    save('fine')
    assert _call(store, 'count_waiting') == {'gap': 2, 'key': 1}

    save('a')
    save('c', synchronized=False, reason='host')
    assert _call(store, 'count_waiting') == {'gap': 1, 'host': 1}


def test_cursors_are_kept_by_source(store: Store) -> None:
    assert _call(store, 'get_cursor', 'wss://a.test') is None
    _call(store, 'set_cursor', 'wss://a.test', 1)
    _call(store, 'set_cursor', 'wss://a.test', 2**53)
    _call(store, 'set_cursor', 'wss://b.test', 5)

    assert _call(store, 'get_cursor', 'wss://a.test') == 2**53
    assert _call(store, 'get_cursor', 'wss://b.test') == 5


def test_sqlite_state_and_records_are_saved_together(tmp_path: Path) -> None:
    store = SQLiteSyncState(tmp_path / 'sync.db')
    store.save(_STATE, {'a.b.c/1': 'cid1'})

    with pytest.raises(sqlite3.Error):
        store.save(replace(_STATE, rev='3kaaaaaaaaa23'), {'a.b.c/2': t.cast('str', object())})

    assert store.get(DID) == _STATE
    assert store.get_records(DID) == {'a.b.c/1': 'cid1'}


def test_sqlite_file_is_shared_by_threads_and_instances(tmp_path: Path) -> None:
    path = tmp_path / 'sync.db'
    stores = [SQLiteSyncState(path) for _ in range(4)]
    start = threading.Barrier(4)

    def save(index: int) -> None:
        start.wait()
        for i in range(25):
            stores[index].save(_STATE, {f'a.b.c/{index}-{i}': 'cid'})

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, range(4)))

    assert len(SQLiteSyncState(path).get_records(DID)) == 100


def test_redis_client_that_was_passed_in_stays_open() -> None:
    redis = FakeRedis()
    RedisSyncState(redis).close()
    asyncio.run(AsyncRedisSyncState(AsyncFakeRedis(redis)).close())

    assert not redis.closed


def test_missing_redis_package_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, 'redis', None)

    with pytest.raises(ImportError, match=r'atproto\[redis\]'):
        RedisSyncState('redis://localhost')
