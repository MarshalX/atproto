import typing as t

import typing_extensions as te
from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core._redis import connect, connect_async

from atproto_oauth._lease import DEFAULT_LEASE, DEFAULT_LOCK_TIMEOUT, hold_lease, hold_lease_async
from atproto_oauth.models import OAuthSessionData, OAuthStateData
from atproto_oauth.stores._codec import Cipher, Codec
from atproto_oauth.stores._protocols import DEFAULT_STATE_TTL

V = t.TypeVar('V', OAuthStateData, OAuthSessionData)

_DEFAULT_PREFIX: t.Final = 'atproto-oauth:'

# a client that lost the answer sends the command again, so repeating a step that was done has to succeed
_COMPARE_AND_SET: t.Final = """
local stored = redis.call('GET', KEYS[1])
if stored == ARGV[2] or (not stored and ARGV[2] == '') then
    return 1
end
if stored ~= ARGV[1] then
    return 0
end
if ARGV[2] == '' then
    redis.call('DEL', KEYS[1])
else
    redis.call('SET', KEYS[1], ARGV[2])
end
return 1
"""
_ACQUIRE: t.Final = """
if redis.call('SET', KEYS[1], ARGV[1], 'NX', 'PX', ARGV[2]) or redis.call('GET', KEYS[1]) == ARGV[1] then
    return 1
end
return 0
"""
_RENEW: t.Final = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ARGV[2])
end
return 0
"""


class RedisClient(te.Protocol):
    """Methods used of ``redis.Redis`` and ``redis.asyncio.Redis``."""

    def get(self, name: str, /) -> t.Any: ...

    def set(self, name: str, value: bytes, /, *, px: t.Optional[int] = None) -> t.Any: ...

    def delete(self, *names: str) -> t.Any: ...

    def eval(self, script: str, numkeys: int, /, *keys_and_args: t.Union[str, bytes, int]) -> t.Any: ...


def _to_milliseconds(seconds: float) -> int:
    return max(1, int(seconds * 1000))


class _StoreFlows(t.Generic[V]):
    def __init__(self, client: RedisClient, prefix: str, codec: Codec, ttl: t.Optional[float] = None) -> None:
        self._client = client
        self._prefix = prefix
        self._codec = codec
        self._ttl = None if ttl is None else _to_milliseconds(ttl)

    def _get_flow(self, key: str) -> Flow[t.Optional[t.Dict[str, t.Any]]]:
        stored = yield call(self._client.get, self._prefix + key)
        return None if stored is None else self._codec.decode(stored)

    def _set_flow(self, key: str, value: V) -> Flow[None]:
        yield call(self._client.set, self._prefix + key, self._codec.encode(value), px=self._ttl)

    def _delete_flow(self, key: str) -> Flow[None]:
        yield call(self._client.delete, self._prefix + key)

    def _compare_and_set_flow(
        self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]
    ) -> Flow[bool]:
        stored = yield call(self._client.get, self._prefix + key)
        if stored is None or not self._codec.is_session(stored, expected):
            return False

        replacement = b'' if value is None else self._codec.encode(value)
        replaced = yield call(self._client.eval, _COMPARE_AND_SET, 1, self._prefix + key, stored, replacement)
        return bool(replaced)


class _Store(_StoreFlows[V]):
    def get(self, key: str) -> t.Optional[t.Dict[str, t.Any]]:
        return run_flow(self._get_flow(key))

    def set(self, key: str, value: V) -> None:
        run_flow(self._set_flow(key, value))

    def delete(self, key: str) -> None:
        run_flow(self._delete_flow(key))


class _SessionStore(_Store[OAuthSessionData]):
    def compare_and_set(self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        return run_flow(self._compare_and_set_flow(key, expected, value))


class _AsyncStore(_StoreFlows[V]):
    async def get(self, key: str) -> t.Optional[t.Dict[str, t.Any]]:
        return await run_flow_async(self._get_flow(key))

    async def set(self, key: str, value: V) -> None:
        await run_flow_async(self._set_flow(key, value))

    async def delete(self, key: str) -> None:
        await run_flow_async(self._delete_flow(key))


class _AsyncSessionStore(_AsyncStore[OAuthSessionData]):
    async def compare_and_set(self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        return await run_flow_async(self._compare_and_set_flow(key, expected, value))


class _LeaseScripts:
    def __init__(self, client: RedisClient, prefix: str) -> None:
        self._client = client
        self._prefix = f'{prefix}lock:'

    def _acquire(self, key: str, owner: str, seconds: float) -> t.Any:
        return self._client.eval(_ACQUIRE, 1, self._prefix + key, owner, _to_milliseconds(seconds))

    def _renew(self, key: str, owner: str, seconds: float) -> t.Any:
        return self._client.eval(_RENEW, 1, self._prefix + key, owner, _to_milliseconds(seconds))

    def _release(self, key: str, owner: str) -> t.Any:
        return self._client.eval(_COMPARE_AND_SET, 1, self._prefix + key, owner, b'')


class _Leases(_LeaseScripts):
    def acquire(self, key: str, owner: str, seconds: float) -> bool:
        return bool(self._acquire(key, owner, seconds))

    def renew(self, key: str, owner: str, seconds: float) -> bool:
        return bool(self._renew(key, owner, seconds))

    def release(self, key: str, owner: str) -> bool:
        return bool(self._release(key, owner))


class _AsyncLeases(_LeaseScripts):
    async def acquire(self, key: str, owner: str, seconds: float) -> bool:
        return bool(await self._acquire(key, owner, seconds))

    async def renew(self, key: str, owner: str, seconds: float) -> bool:
        return bool(await self._renew(key, owner, seconds))

    async def release(self, key: str, owner: str) -> bool:
        return bool(await self._release(key, owner))


class RedisStorage:
    """Sessions, authorization requests and the refresh lock in Redis.

    Processes on any number of machines can share the server. Needs the ``redis`` package, which
    ``pip install "atproto[redis]"`` installs. Give the client all three parts::

        storage = RedisStorage('redis://localhost:6379/0')
        client = OAuthClient(
            metadata, state_store=storage.states, session_store=storage.sessions, lock=storage.lock
        )

    Warning:
        Sessions hold tokens and private keys. Protect the server with a password and TLS, or pass ``cipher``
        to encrypt the values. DIDs and the ``state`` of authorization requests are not encrypted.
        Sessions are gone when the server evicts or does not persist them.

    Args:
        redis: URL of the server or a client of the ``redis`` package. The cipher must return ASCII
            when the client has ``decode_responses``.
        prefix: Prefix of the keys.
        cipher: Encryption of the values, for example ``cryptography.fernet.Fernet``.
        state_ttl: Seconds an authorization request is kept for. At least the ``state_ttl`` of the client.
        lease: Seconds after which the lock of a crashed process is given to another one.
        lock_timeout: Seconds to wait for the lock before raising an error.

    Attributes:
        states: Storage of authorization requests in progress.
        sessions: Storage of sessions.
    """

    def __init__(
        self,
        redis: t.Union[str, RedisClient],
        *,
        prefix: str = _DEFAULT_PREFIX,
        cipher: t.Optional[Cipher] = None,
        state_ttl: float = DEFAULT_STATE_TTL,
        lease: float = DEFAULT_LEASE,
        lock_timeout: float = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        client: RedisClient = connect(redis) if isinstance(redis, str) else redis
        self._own_client: t.Any = client if isinstance(redis, str) else None
        codec = Codec(cipher)
        self._leases = _Leases(client, prefix)
        self._lease = lease
        self._lock_timeout = lock_timeout
        self.states: _Store[OAuthStateData] = _Store(client, f'{prefix}state:', codec, state_ttl)
        self.sessions = _SessionStore(client, f'{prefix}session:', codec)

    def lock(self, did: str) -> t.ContextManager[None]:
        """Lock the session of an account for every process that uses the server."""
        return hold_lease(self._leases, did, self._lease, self._lock_timeout)

    def close(self) -> None:
        """Close the connections to the server, unless they belong to a client that was passed in."""
        if self._own_client is not None:
            self._own_client.close()


class AsyncRedisStorage:
    """Asynchronous counterpart of :class:`RedisStorage`. Takes a URL or a client of ``redis.asyncio``."""

    def __init__(
        self,
        redis: t.Union[str, RedisClient],
        *,
        prefix: str = _DEFAULT_PREFIX,
        cipher: t.Optional[Cipher] = None,
        state_ttl: float = DEFAULT_STATE_TTL,
        lease: float = DEFAULT_LEASE,
        lock_timeout: float = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        client: RedisClient = connect_async(redis) if isinstance(redis, str) else redis
        self._own_client: t.Any = client if isinstance(redis, str) else None
        codec = Codec(cipher)
        self._leases = _AsyncLeases(client, prefix)
        self._lease = lease
        self._lock_timeout = lock_timeout
        self.states: _AsyncStore[OAuthStateData] = _AsyncStore(client, f'{prefix}state:', codec, state_ttl)
        self.sessions = _AsyncSessionStore(client, f'{prefix}session:', codec)

    def lock(self, did: str) -> t.AsyncContextManager[None]:
        """Lock the session of an account for every process that uses the server."""
        return hold_lease_async(self._leases, did, self._lease, self._lock_timeout)

    async def close(self) -> None:
        """Close the connections to the server, unless they belong to a client that was passed in."""
        if self._own_client is not None:
            await self._own_client.aclose()
