import asyncio
import builtins
import contextlib
import dataclasses
import inspect
import sqlite3
import sys
import threading
import time
import typing as t
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anyio
import pytest
import typing_extensions as te
from atproto_crypto.jwk import generate_p256_jwk
from atproto_oauth import AuthMethod, OAuthSessionData, OAuthStateData, TokenSet
from atproto_oauth.exceptions import OAuthError
from atproto_oauth.stores import AsyncRedisStorage, AsyncSQLiteStorage, RedisStorage, SQLiteStorage
from cryptography.fernet import Fernet, MultiFernet

from tests.clock import Clock
from tests.test_atproto_oauth.fake_redis import AsyncFakeRedis, FakeRedis

DID = 'did:plc:alicealicealicealiceali2'
_JWK = generate_p256_jwk()

_Storage = t.Union[SQLiteStorage, AsyncSQLiteStorage, RedisStorage, AsyncRedisStorage]
_CreateStorage = t.Callable[..., _Storage]


def _build_session(token: str = 'ACCESS-1') -> OAuthSessionData:  # noqa: S107
    token_set = TokenSet(
        'https://auth.test', DID, 'https://pds.test', 'atproto', token, refresh_token='REFRESH', expires_at=5
    )
    return OAuthSessionData(_JWK, AuthMethod('none'), token_set)


def _build_state(app_state: str = 'app') -> OAuthStateData:
    return OAuthStateData(
        'https://auth.test', _JWK, AuthMethod('none'), 'VERIFIER', 'http://127.0.0.1/', 1.0, app_state=app_state
    )


async def _await(awaitable: t.Awaitable[t.Any]) -> t.Any:
    return await awaitable


def _call(method: t.Callable[..., t.Any], *args: t.Any) -> t.Any:
    result = method(*args)
    return asyncio.run(_await(result)) if inspect.isawaitable(result) else result


@pytest.fixture(params=['sqlite', 'async-sqlite', 'redis', 'async-redis', 'redis-text'])
def create_storage(request: pytest.FixtureRequest, tmp_path: Path) -> t.Iterator[_CreateStorage]:
    """Create storages that share their content, like processes that use the same file or server."""
    kind: str = request.param
    path = tmp_path / 'oauth.sqlite3'
    fake_redis = FakeRedis(decode_responses=kind == 'redis-text')
    storages: t.List[_Storage] = []

    def create(**kwargs: t.Any) -> _Storage:
        storage: _Storage
        if kind == 'sqlite':
            storage = SQLiteStorage(path, **kwargs)
        elif kind == 'async-sqlite':
            storage = AsyncSQLiteStorage(path, **kwargs)
        elif kind == 'async-redis':
            storage = AsyncRedisStorage(AsyncFakeRedis(fake_redis), **kwargs)
        else:
            storage = RedisStorage(fake_redis, **kwargs)

        storages.append(storage)
        return storage

    yield create

    for storage in storages:
        _call(storage.close)


@pytest.fixture
def sqlite_storage(tmp_path: Path) -> t.Iterator[SQLiteStorage]:
    storage = SQLiteStorage(tmp_path / 'oauth.sqlite3')
    yield storage
    storage.close()


def test_sessions_are_shared(create_storage: _CreateStorage) -> None:
    first, second = create_storage(), create_storage()
    assert _call(first.sessions.get, DID) is None
    _call(first.sessions.delete, DID)

    _call(first.sessions.set, DID, _build_session('ACCESS-1'))
    _call(first.sessions.set, DID, _build_session('ACCESS-2'))
    assert OAuthSessionData.from_dict(_call(second.sessions.get, DID)) == _build_session('ACCESS-2')

    _call(second.sessions.delete, DID)
    assert _call(first.sessions.get, DID) is None


def test_states_are_shared(create_storage: _CreateStorage) -> None:
    first, second = create_storage(), create_storage()
    state = _build_state('caf\u00e9 \ud800')
    _call(first.states.set, 'key', state)

    assert OAuthStateData.from_dict(_call(second.states.get, 'key')) == state
    assert _call(second.sessions.get, 'key') is None

    _call(second.states.delete, 'key')
    _call(second.states.delete, 'key')
    assert _call(first.states.get, 'key') is None


def test_state_expires(create_storage: _CreateStorage, clock: Clock) -> None:
    storage = create_storage(state_ttl=60)
    _call(storage.states.set, 'key', _build_state())
    clock.advance(59)
    assert _call(storage.states.get, 'key') is not None

    clock.advance(2)
    assert _call(storage.states.get, 'key') is None


def test_expected_session_is_replaced(create_storage: _CreateStorage) -> None:
    sessions = create_storage().sessions
    old, new = _build_session('ACCESS-1'), _build_session('ACCESS-2')
    _call(sessions.set, DID, old)

    assert _call(sessions.compare_and_set, DID, old, new) is True
    assert _call(sessions.get, DID) == new.to_dict()

    assert _call(sessions.compare_and_set, DID, new, None) is True
    assert _call(sessions.get, DID) is None


@pytest.mark.parametrize('value', [_build_session('ACCESS-3'), None])
def test_newer_session_is_not_replaced(create_storage: _CreateStorage, value: t.Optional[OAuthSessionData]) -> None:
    sessions = create_storage().sessions
    old, new = _build_session('ACCESS-1'), _build_session('ACCESS-2')

    assert _call(sessions.compare_and_set, DID, old, value) is False
    assert _call(sessions.get, DID) is None

    _call(sessions.set, DID, new)
    assert _call(sessions.compare_and_set, DID, old, value) is False
    assert _call(sessions.get, DID) == new.to_dict()


def test_values_are_encrypted_and_the_key_can_be_rotated(create_storage: _CreateStorage) -> None:
    old_key, new_key = Fernet(Fernet.generate_key()), Fernet(Fernet.generate_key())
    old, new = _build_session('ACCESS-1'), _build_session('ACCESS-2')
    _call(create_storage(cipher=old_key).sessions.set, DID, old)

    rotated = create_storage(cipher=MultiFernet([new_key, old_key])).sessions
    assert _call(rotated.get, DID) == old.to_dict()
    assert _call(rotated.compare_and_set, DID, old, new) is True
    assert _call(create_storage(cipher=new_key).sessions.get, DID) == new.to_dict()


@pytest.mark.parametrize('cipher', [None, Fernet(Fernet.generate_key())])
def test_unreadable_session_is_an_error_without_secrets(
    create_storage: _CreateStorage, cipher: t.Optional[Fernet]
) -> None:
    session = _build_session()
    _call(create_storage(cipher=Fernet(Fernet.generate_key())).sessions.set, DID, session)
    sessions = create_storage(cipher=cipher).sessions

    with pytest.raises(ValueError, match='Was the encryption key changed') as e:
        _call(sessions.get, DID)

    assert 'ACCESS' not in str(e.value)
    assert _call(sessions.compare_and_set, DID, session, None) is False

    _call(sessions.set, DID, session)
    assert _call(sessions.get, DID) == session.to_dict()


def test_lock_is_held_by_one(create_storage: _CreateStorage) -> None:
    first, second = create_storage(), create_storage(lock_timeout=0.1)
    leases, others = first._leases, second._leases

    assert _call(leases.acquire, DID, 'one', 10) is True
    assert _call(others.acquire, DID, 'two', 10) is False
    assert _call(others.acquire, 'did:plc:other', 'two', 10) is True
    assert _call(others.renew, DID, 'two', 10) is False
    assert _call(others.release, DID, 'two') is False
    assert _call(leases.renew, DID, 'one', 10) is True
    assert _call(leases.release, DID, 'one') is True
    assert _call(others.acquire, DID, 'two', 10) is True


def test_lease_of_a_crashed_holder_expires(create_storage: _CreateStorage, clock: Clock) -> None:
    leases = create_storage()._leases
    assert _call(leases.acquire, DID, 'crashed', 10) is True
    clock.advance(11)

    assert _call(leases.acquire, DID, 'next', 10) is True
    assert _call(leases.renew, DID, 'crashed', 10) is False
    assert _call(leases.release, DID, 'crashed') is False
    assert _call(leases.renew, DID, 'next', 10) is True


def _hold(storage: _Storage, body: t.Callable[[], None]) -> None:
    if isinstance(storage, (SQLiteStorage, RedisStorage)):
        with storage.lock(DID):
            body()

        return

    lock = storage.lock(DID)

    async def hold() -> None:
        async with lock:
            await asyncio.to_thread(body)

    asyncio.run(hold())


def test_renewal_moves_the_end_of_a_lease(create_storage: _CreateStorage, clock: Clock) -> None:
    leases = create_storage()._leases
    assert _call(leases.acquire, DID, 'one', 1000) is True
    assert _call(leases.renew, DID, 'one', 10) is True
    clock.advance(11)

    assert _call(leases.acquire, DID, 'two', 1000) is True


def test_lock_is_renewed_and_released(create_storage: _CreateStorage, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_oauth._lease._RENEWALS_PER_LEASE', 100_000)
    storage, other = create_storage(lease=1000), create_storage(lease=1000, lock_timeout=0.1)
    is_renewed = threading.Semaphore(0)
    renew: t.Callable[..., t.Any] = storage._leases.renew

    def spy(key: str, owner: str, seconds: float) -> t.Any:
        assert seconds == 1000
        is_renewed.release()
        return renew(key, owner, seconds)

    monkeypatch.setattr(storage._leases, 'renew', spy)

    def wait_for_renewals() -> None:
        assert all(is_renewed.acquire(timeout=30) for _ in range(3))
        with pytest.raises(OAuthError, match='Timed out'):
            _hold(other, lambda: None)

    _hold(storage, wait_for_renewals)
    _hold(other, lambda: None)


def test_lock_is_released_after_an_error(create_storage: _CreateStorage) -> None:
    storage = create_storage(lock_timeout=0.1)

    def fail() -> None:
        raise RuntimeError('failed')

    with pytest.raises(RuntimeError, match='failed'):
        _hold(storage, fail)

    _hold(storage, lambda: None)


def test_lock_excludes_threads(create_storage: _CreateStorage) -> None:
    storage = create_storage()
    holders: t.List[int] = []
    counts: t.List[int] = []

    def body() -> None:
        holders.append(1)
        counts.append(len(holders))
        time.sleep(0.01)
        holders.pop()

    with ThreadPoolExecutor(4) as pool:
        for future in [pool.submit(_hold, storage, body) for _ in range(8)]:
            future.result()

    assert counts == [1] * 8


@pytest.mark.asyncio
async def test_cancelled_waiter_leaves_no_lock_behind(tmp_path: Path) -> None:
    storage = AsyncSQLiteStorage(tmp_path / 'oauth.sqlite3', lock_timeout=0.2)
    acquire = storage._storage._leases.acquire
    started = threading.Event()

    def acquire_slowly(key: str, owner: str, seconds: float) -> bool:
        started.set()
        time.sleep(0.1)
        return acquire(key, owner, seconds)

    async def hold() -> None:
        async with storage.lock(DID):
            pytest.fail('The lock was given to a cancelled task')

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(storage._storage._leases, 'acquire', acquire_slowly)
        task = asyncio.ensure_future(hold())
        await asyncio.to_thread(started.wait)
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

        assert task.cancelled()

    await asyncio.sleep(0.2)
    async with storage.lock(DID):
        pass

    await storage.close()


class _SlowRedis(AsyncFakeRedis):
    @te.override
    async def eval(self, script: str, numkeys: int, *keys_and_args: t.Union[str, bytes, int]) -> int:
        await asyncio.sleep(0.01)
        return await super().eval(script, numkeys, *keys_and_args)


@pytest.mark.asyncio
@pytest.mark.parametrize('kind', ['sqlite', 'redis'])
async def test_lock_is_released_in_a_cancelled_scope(tmp_path: Path, kind: str) -> None:
    storage: t.Union[AsyncSQLiteStorage, AsyncRedisStorage] = (
        AsyncSQLiteStorage(tmp_path / 'oauth.sqlite3', lock_timeout=0.2)
        if kind == 'sqlite'
        else AsyncRedisStorage(_SlowRedis(FakeRedis()), lock_timeout=0.2)
    )
    with anyio.CancelScope() as scope:
        async with storage.lock(DID):
            scope.cancel()
            await asyncio.sleep(5)

    assert scope.cancelled_caught
    async with storage.lock(DID):
        pass

    await storage.close()


@pytest.mark.asyncio
async def test_lock_granted_to_a_cancelled_scope_is_released(tmp_path: Path) -> None:
    storage = AsyncSQLiteStorage(tmp_path / 'oauth.sqlite3', lock_timeout=0.2)
    acquire = storage._storage._leases.acquire

    def acquire_slowly(key: str, owner: str, seconds: float) -> bool:
        time.sleep(0.3)
        return acquire(key, owner, seconds)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(storage._storage._leases, 'acquire', acquire_slowly)
        with anyio.move_on_after(0.05):
            async with storage.lock(DID):
                pytest.fail('The lock was given to a cancelled scope')

    await asyncio.sleep(0.4)
    async with storage.lock(DID):
        pass

    await storage.close()


@pytest.mark.asyncio
async def test_async_sqlite_does_not_block_the_event_loop(tmp_path: Path) -> None:
    storage = AsyncSQLiteStorage(tmp_path / 'oauth.sqlite3')
    await storage.sessions.set(DID, _build_session())
    blocker = sqlite3.connect(tmp_path / 'oauth.sqlite3', isolation_level=None)
    blocker.execute('BEGIN IMMEDIATE')

    write = asyncio.ensure_future(storage.sessions.set(DID, _build_session('ACCESS-2')))
    await asyncio.sleep(0.05)
    # a blocked loop would get here only after the write has failed
    assert not write.done()

    blocker.execute('COMMIT')
    blocker.close()
    await write
    assert await storage.sessions.get(DID) == _build_session('ACCESS-2').to_dict()
    await storage.close()


def test_sqlite_lease_from_before_the_clock_was_set_back(
    sqlite_storage: SQLiteStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    leases, now = sqlite_storage._leases, time.time()
    monkeypatch.setattr('atproto_oauth.stores.sqlite.time.time', lambda: now + 3600)
    assert leases.acquire(DID, 'crashed', 10)

    monkeypatch.setattr('atproto_oauth.stores.sqlite.time.time', lambda: now)
    assert leases.acquire(DID, 'next', 10)
    assert not leases.acquire(DID, 'other', 10)


def test_sqlite_sessions_survive_a_power_failure(sqlite_storage: SQLiteStorage) -> None:
    with sqlite_storage._database.connect() as connection:
        assert connection.execute('PRAGMA synchronous').fetchone() == (2,)


def test_sqlite_removes_expired_states(tmp_path: Path, clock: Clock) -> None:
    storage = SQLiteStorage(tmp_path / 'oauth.sqlite3', state_ttl=60)
    for index in range(5):
        storage.states.set(f'key-{index}', _build_state())

    clock.advance(61)
    storage.states.set('fresh', _build_state())

    with storage._database.connect() as connection:
        assert connection.execute('SELECT key FROM oauth_state').fetchall() == [('fresh',)]

    storage.close()


def test_encrypted_sqlite_file_has_no_secrets(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / 'oauth.sqlite3', cipher=Fernet(Fernet.generate_key()))
    storage.sessions.set(DID, _build_session())
    storage.states.set('key', _build_state())
    content = b''.join(path.read_bytes() for path in tmp_path.iterdir())
    storage.close()

    assert DID.encode() in content
    for secret in ('ACCESS-1', 'REFRESH', 'VERIFIER', _JWK['d']):
        assert secret.encode() not in content


def test_sqlite_failed_write_is_rolled_back(sqlite_storage: SQLiteStorage) -> None:
    sqlite_storage.sessions.set(DID, _build_session())
    broken = dataclasses.replace(_build_session(), dpop_jwk={'d': t.cast('str', object())})

    with pytest.raises(TypeError):
        sqlite_storage.sessions.set(DID, broken)

    sqlite_storage.sessions.set(DID, _build_session('ACCESS-2'))
    assert sqlite_storage.sessions.get(DID) == _build_session('ACCESS-2').to_dict()


def test_redis_session_changed_between_the_read_and_the_write_is_kept() -> None:
    redis = FakeRedis()
    sessions = RedisStorage(redis).sessions
    old, newer = _build_session('ACCESS-1'), _build_session('ACCESS-2')
    sessions.set(DID, old)

    redis.before_script = lambda: sessions.set(DID, newer)
    assert sessions.compare_and_set(DID, old, _build_session('ACCESS-3')) is False
    assert sessions.get(DID) == newer.to_dict()


def test_redis_keys_have_the_prefix_and_states_expire() -> None:
    redis = FakeRedis()
    storage = RedisStorage(redis, prefix='app:')
    storage.sessions.set(DID, _build_session())
    storage.states.set('key', _build_state())

    with storage.lock(DID):
        expirations = {name: expires_at is not None for name, (_, expires_at) in redis.values.items()}

    assert expirations == {f'app:session:{DID}': False, 'app:state:key': True, f'app:lock:{DID}': True}


@pytest.mark.parametrize('storage_cls', [RedisStorage, AsyncRedisStorage])
def test_missing_redis_package(
    storage_cls: t.Type[t.Union[RedisStorage, AsyncRedisStorage]], monkeypatch: pytest.MonkeyPatch
) -> None:
    for module in ('redis', 'redis.asyncio'):
        monkeypatch.setitem(sys.modules, module, None)

    with pytest.raises(ImportError, match=r'pip install "atproto\[redis\]"'):
        storage_cls('redis://localhost')


def test_storages_import_their_packages_on_use(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import_module = builtins.__import__

    def refuse(name: str, *args: t.Any, **kwargs: t.Any) -> t.Any:
        if name in {'redis', 'sqlite3'}:
            raise ImportError(name)

        return import_module(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', refuse)

    storage = SQLiteStorage(tmp_path / 'oauth.sqlite3')
    RedisStorage(FakeRedis())
    with pytest.raises(ImportError, match='sqlite3'):
        storage.sessions.get(DID)
