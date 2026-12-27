"""Storages on a real Redis server, which ``ATPROTO_TEST_REDIS_URL`` points to."""

import asyncio
import contextlib
import dataclasses
import multiprocessing
import os
import secrets
import time
import typing as t

import pytest
from atproto_crypto.jwk import generate_p256_jwk
from atproto_oauth import AuthMethod, OAuthSessionData, OAuthStateData, TokenSet
from atproto_oauth.exceptions import OAuthError
from atproto_oauth.stores import AsyncRedisStorage, RedisStorage
from atproto_repo.sync import AsyncRedisSyncState, RedisSyncState, RepoState
from atproto_server.middleware import AsyncRedisRateLimitStore, RedisRateLimitStore

_URL: t.Final = os.environ.get('ATPROTO_TEST_REDIS_URL', '')
_DID: t.Final = 'did:plc:alicealicealicealiceali2'
_JWK: t.Final = generate_p256_jwk()
_PROCESSES: t.Final = 4
_ROUNDS: t.Final = 25

pytestmark = pytest.mark.skipif(not _URL, reason='ATPROTO_TEST_REDIS_URL is not set')


@pytest.fixture
def prefix() -> t.Iterator[str]:
    redis: t.Any = pytest.importorskip('redis')
    prefix = f'atproto-test-{secrets.token_hex(8)}:'
    yield prefix

    with contextlib.closing(redis.Redis.from_url(_URL)) as client:
        for key in client.scan_iter(f'{prefix}*'):
            client.delete(key)


@pytest.fixture(params=[False, True], ids=['bytes', 'text'])
def client(request: pytest.FixtureRequest) -> t.Iterator[t.Any]:
    redis: t.Any = pytest.importorskip('redis')
    with contextlib.closing(redis.Redis.from_url(_URL, decode_responses=request.param)) as client:
        yield client


def _expire(client: t.Any, pattern: str, seconds: float) -> None:
    """Check when the only key of a pattern expires, and make it expire now."""
    (key,) = client.scan_iter(pattern)
    assert 0 < client.pttl(key) <= seconds * 1000
    client.pexpire(key, 1)
    while client.exists(key):
        time.sleep(0.001)


def _build_session(token: str) -> OAuthSessionData:
    token_set = TokenSet('https://auth.test', _DID, 'https://pds.test', 'atproto', token)
    return OAuthSessionData(_JWK, AuthMethod('none'), token_set)


def _build_state() -> OAuthStateData:
    return OAuthStateData('https://auth.test', _JWK, AuthMethod('none'), 'VERIFIER', 'http://127.0.0.1/', 1.0)


def _run_processes(target: t.Callable[..., None], *args: t.Any) -> None:
    context = multiprocessing.get_context('spawn')
    processes = [context.Process(target=target, args=args) for _ in range(_PROCESSES)]
    for process in processes:
        process.start()
    for process in processes:
        process.join(120)

    assert [process.exitcode for process in processes] == [0] * _PROCESSES


def _get_token(storage: RedisStorage) -> int:
    session = storage.sessions.get(_DID)
    assert session is not None
    return int(OAuthSessionData.from_dict(session).token_set.access_token)


def test_sessions_and_states(client: t.Any, prefix: str) -> None:
    storage = RedisStorage(client, prefix=prefix, state_ttl=60)
    old, new = _build_session('1'), _build_session('2')
    storage.sessions.set(_DID, old)
    storage.states.set('key', _build_state())

    assert storage.states.get('key') == _build_state().to_dict()
    assert storage.sessions.compare_and_set(_DID, new, old) is False
    assert storage.sessions.compare_and_set(_DID, old, new) is True
    assert storage.sessions.get(_DID) == new.to_dict()
    assert storage.sessions.compare_and_set(_DID, new, None) is True
    assert storage.sessions.get(_DID) is None

    _expire(client, f'{prefix}*', 60)
    assert storage.states.get('key') is None


def test_asynchronous_storages(client: t.Any, prefix: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_oauth._lease._RENEWALS_PER_LEASE', 1000)

    async def use() -> None:
        storage = AsyncRedisStorage(_URL, prefix=prefix, lease=60)
        async with storage.lock(_DID):
            (key,) = client.scan_iter(f'{prefix}*')
            client.pexpire(key, 30_000)
            while client.pttl(key) <= 30_000:  # noqa: ASYNC110
                await asyncio.sleep(0.01)

            await storage.sessions.set(_DID, _build_session('1'))
            other = AsyncRedisStorage(_URL, prefix=prefix, lock_timeout=0)
            with pytest.raises(OAuthError, match='Timed out'):
                async with other.lock(_DID):
                    pass
            await other.close()
        assert await storage.sessions.compare_and_set(_DID, _build_session('1'), _build_session('2'))
        await storage.close()

        state = AsyncRedisSyncState(_URL, prefix=prefix)
        await state.save(RepoState(_DID), {'a.b.c/1': 'cid'})
        assert await state.get(_DID) == RepoState(_DID)
        assert await state.get_records(_DID) == {'a.b.c/1': 'cid'}
        await state.close()

        store = AsyncRedisRateLimitStore(_URL, prefix=prefix)
        assert [usage.used for usage in await store.consume('a', 2, [1, 60])] == [2, 2]
        await store.close()

    asyncio.run(use())


def _add_under_the_lock(prefix: str) -> None:
    storage = RedisStorage(_URL, prefix=prefix)
    for _ in range(_ROUNDS):
        with storage.lock(_DID):
            storage.sessions.set(_DID, _build_session(str(_get_token(storage) + 1)))


def test_lock_holds_between_processes(prefix: str) -> None:
    storage = RedisStorage(_URL, prefix=prefix)
    storage.sessions.set(_DID, _build_session('0'))
    _run_processes(_add_under_the_lock, prefix)

    assert _get_token(storage) == _PROCESSES * _ROUNDS


def _add_with_compare_and_set(prefix: str) -> None:
    sessions = RedisStorage(_URL, prefix=prefix).sessions
    # equal sessions of two processes would count as one replacement that was sent twice
    scope = f'atproto {secrets.token_hex(4)}'
    done = 0
    while done < _ROUNDS:
        old = OAuthSessionData.from_dict(t.cast('t.Dict[str, t.Any]', sessions.get(_DID)))
        token = str(int(old.token_set.access_token) + 1)
        new = dataclasses.replace(old, token_set=dataclasses.replace(old.token_set, access_token=token, scope=scope))
        done += sessions.compare_and_set(_DID, old, new)


def test_only_one_process_replaces_a_session(prefix: str) -> None:
    storage = RedisStorage(_URL, prefix=prefix)
    storage.sessions.set(_DID, _build_session('0'))
    _run_processes(_add_with_compare_and_set, prefix)

    assert _get_token(storage) == _PROCESSES * _ROUNDS


def _hold_the_lock_and_crash(prefix: str) -> None:
    RedisStorage(_URL, prefix=prefix, lease=1.0).lock(_DID).__enter__()
    os._exit(0)


def test_lock_of_a_crashed_process_expires(prefix: str) -> None:
    process = multiprocessing.get_context('spawn').Process(target=_hold_the_lock_and_crash, args=(prefix,))
    process.start()
    process.join(60)
    assert process.exitcode == 0

    with RedisStorage(_URL, prefix=prefix).lock(_DID):
        pass


def _consume(prefix: str) -> None:
    store = RedisRateLimitStore(_URL, prefix=prefix)
    for _ in range(_ROUNDS):
        store.consume('a', 2, [60, 3600])


def test_rate_limit_counts_every_process(client: t.Any, prefix: str) -> None:
    _run_processes(_consume, prefix)
    usages = RedisRateLimitStore(client, prefix=prefix).consume('a', 0, [60, 3600])

    assert [usage.used for usage in usages] == [2 * _PROCESSES * _ROUNDS] * 2
    assert 0 < usages[0].resets_in <= 60 < usages[1].resets_in <= 3600


def test_rate_limit_window_starts_again(client: t.Any, prefix: str) -> None:
    store = RedisRateLimitStore(client, prefix=prefix)
    assert store.consume('a', 3, [60])[0].used == 3
    _expire(client, f'{prefix}*', 60)

    assert store.consume('a', 1, [60])[0].used == 1


def _save_repositories(prefix: str) -> None:
    state = RedisSyncState(_URL, prefix=prefix)
    own = secrets.token_hex(4)
    for number in range(_ROUNDS):
        state.save(RepoState(_DID), {f'a.b.c/{own}-{number}': 'cid'})
        state.save(RepoState(f'did:web:{own}-{number}', synchronized=False, reason='gap', retry_at=float(number)), {})


def test_sync_state_of_several_processes(client: t.Any, prefix: str) -> None:
    _run_processes(_save_repositories, prefix)
    state = RedisSyncState(client, prefix=prefix)

    assert len(state.get_records(_DID)) == _PROCESSES * _ROUNDS
    assert state.count_waiting() == {'gap': _PROCESSES * _ROUNDS}
    assert len(state.get_due(0.0, 100)) == _PROCESSES
    assert state.get(_DID) == RepoState(_DID)


def test_asynchronous_storages_made_before_the_loop(prefix: str) -> None:
    storage = AsyncRedisStorage(_URL, prefix=prefix)
    state = AsyncRedisSyncState(_URL, prefix=prefix)
    store = AsyncRedisRateLimitStore(_URL, prefix=prefix)

    async def use() -> None:
        await asyncio.gather(
            *(storage.sessions.set(str(i), _build_session('1')) for i in range(50)),
            *(state.set_cursor(str(i), i) for i in range(50)),
            *(store.consume('a', 1, [60]) for _ in range(50)),
        )
        for closeable in (storage, state, store):
            await closeable.close()

    # an application that is tested has a loop per test
    asyncio.run(use())
    asyncio.run(use())

    assert RedisRateLimitStore(_URL, prefix=prefix).consume('a', 0, [60])[0].used == 100


class _Loss:
    """Makes a client that loses one answer, after the server has done the command."""

    def __init__(self, retries: int) -> None:
        redis: t.Any = pytest.importorskip('redis')
        retry: t.Any = pytest.importorskip('redis.retry')
        backoff: t.Any = pytest.importorskip('redis.backoff')
        self.error: t.Type[Exception] = redis.ConnectionError
        self._answers_left: t.Optional[int] = None
        loss = self
        base: t.Any = redis.Connection

        class Connection(base):
            def read_response(self, *args: t.Any, **kwargs: t.Any) -> t.Any:
                answer: t.Any = base.read_response(self, *args, **kwargs)
                if loss.is_now():
                    base.disconnect(self)
                    raise redis.ConnectionError('Answer is lost')

                return answer

        pool = redis.ConnectionPool.from_url(
            _URL,
            connection_class=Connection,
            retry=retry.Retry(backoff.NoBackoff(), retries),
            retry_on_error=[redis.ConnectionError],
        )
        self.client: t.Any = redis.Redis(connection_pool=pool)
        self.client.ping()

    def lose(self, number: int) -> None:
        """Lose the answer with this number, counted from 1."""
        self._answers_left = number

    def is_now(self) -> bool:
        if self._answers_left is None:
            return False

        self._answers_left -= 1
        if self._answers_left:
            return False

        self._answers_left = None
        return True

    @property
    def is_done(self) -> bool:
        return self._answers_left is None


def test_step_is_sent_again_when_its_answer_is_lost(prefix: str) -> None:
    loss = _Loss(retries=1)
    storage = RedisStorage(loss.client, prefix=prefix, lock_timeout=0)
    other = RedisStorage(_URL, prefix=prefix, lock_timeout=0)

    loss.lose(1)
    with storage.lock(_DID):
        assert loss.is_done
        with pytest.raises(OAuthError, match='Timed out'), other.lock(_DID):
            pass

        loss.lose(1)

    assert loss.is_done
    with other.lock(_DID):
        pass

    old, new = _build_session('1'), _build_session('2')
    storage.sessions.set(_DID, old)
    # the first answer has the stored session
    loss.lose(2)
    assert storage.sessions.compare_and_set(_DID, old, new) is True
    assert loss.is_done
    assert storage.sessions.get(_DID) == new.to_dict()

    loss.lose(2)
    assert storage.sessions.compare_and_set(_DID, new, None) is True
    assert loss.is_done
    assert storage.sessions.get(_DID) is None


def test_lock_is_released_when_the_answer_is_lost(prefix: str) -> None:
    loss = _Loss(retries=0)
    loss.lose(1)
    with pytest.raises(loss.error, match='lost'), RedisStorage(loss.client, prefix=prefix).lock(_DID):
        pass

    with RedisStorage(_URL, prefix=prefix, lock_timeout=0).lock(_DID):
        pass
