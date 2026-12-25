import json
import typing as t
from collections import Counter
from dataclasses import asdict

import typing_extensions as te
from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core._redis import connect, connect_async

from atproto_repo.sync.state import RepoState, is_due

if t.TYPE_CHECKING:
    from atproto_repo.sync.state import Reason, Records

_DEFAULT_PREFIX: t.Final = 'atproto-sync:'

_SAVE: t.Final = """
redis.call('SET', KEYS[1], ARGV[2])
for path, cid in pairs(cjson.decode(ARGV[4])) do
    if cid == '' then
        redis.call('HDEL', KEYS[2], path)
    else
        redis.call('HSET', KEYS[2], path, cid)
    end
end
if ARGV[3] == '' then
    redis.call('ZREM', KEYS[3], ARGV[1])
    redis.call('HDEL', KEYS[4], ARGV[1])
else
    redis.call('ZADD', KEYS[3], ARGV[3], ARGV[1])
    redis.call('HSET', KEYS[4], ARGV[1], ARGV[5])
end
return 1
"""


class RedisClient(te.Protocol):
    """Methods used of ``redis.Redis`` and ``redis.asyncio.Redis``."""

    def get(self, name: str, /) -> t.Any: ...

    def set(self, name: str, value: t.Union[str, int], /) -> t.Any: ...

    def hgetall(self, name: str, /) -> t.Any: ...

    def hvals(self, name: str, /) -> t.Any: ...

    def zrangebyscore(
        self, name: str, min: str, max: float, /, start: t.Optional[int] = None, num: t.Optional[int] = None
    ) -> t.Any: ...

    def eval(self, script: str, numkeys: int, /, *keys_and_args: str) -> t.Any: ...


def _to_str(value: t.Union[str, bytes]) -> str:
    return value.decode('UTF-8') if isinstance(value, bytes) else value


class _RedisFlows:
    def __init__(self, client: RedisClient, prefix: str) -> None:
        self._client = client
        self._prefix = prefix

    def _get_flow(self, did: str) -> Flow[t.Optional[RepoState]]:
        stored = yield call(self._client.get, f'{self._prefix}repo:{did}')
        return None if stored is None else RepoState(**json.loads(stored))

    def _save_flow(self, state: RepoState, records: 'Records') -> Flow[None]:
        did = state.did
        yield call(
            self._client.eval,
            _SAVE,
            4,
            f'{self._prefix}repo:{did}',
            f'{self._prefix}records:{did}',
            f'{self._prefix}due',
            f'{self._prefix}reasons',
            did,
            json.dumps(asdict(state)),
            repr(state.retry_at) if is_due(state) else '',
            json.dumps({path: cid or '' for path, cid in records.items()}),
            state.reason or '',
        )

    def _get_records_flow(self, did: str) -> Flow[t.Dict[str, str]]:
        stored = yield call(self._client.hgetall, f'{self._prefix}records:{did}')
        return {_to_str(path): _to_str(cid) for path, cid in stored.items()}

    def _get_due_flow(self, now: float, limit: int) -> Flow[t.List[str]]:
        dids = yield call(self._client.zrangebyscore, f'{self._prefix}due', '-inf', now, start=0, num=limit)
        return [_to_str(did) for did in dids]

    def _count_waiting_flow(self) -> Flow[t.Dict['Reason', int]]:
        stored = yield call(self._client.hvals, f'{self._prefix}reasons')
        return dict(Counter(t.cast('Reason', _to_str(reason)) for reason in stored))

    def _get_cursor_flow(self, source: str) -> Flow[t.Optional[int]]:
        stored = yield call(self._client.get, f'{self._prefix}cursor:{source}')
        return None if stored is None else int(stored)

    def _set_cursor_flow(self, source: str, cursor: int) -> Flow[None]:
        yield call(self._client.set, f'{self._prefix}cursor:{source}', cursor)


class RedisSyncState(_RedisFlows):
    """State in Redis. Needs the ``redis`` package, which ``pip install "atproto[redis]"`` installs.

    Warning:
        The server must persist its data and evict nothing.

    Args:
        redis: URL of the server or a client of the ``redis`` package.
        prefix: Prefix of the keys. On a cluster it must have a hash tag, such as ``{atproto-sync}:``.
    """

    def __init__(self, redis: t.Union[str, RedisClient], *, prefix: str = _DEFAULT_PREFIX) -> None:
        client: RedisClient = connect(redis) if isinstance(redis, str) else redis
        self._own_client: t.Any = client if isinstance(redis, str) else None
        super().__init__(client, prefix)

    def get(self, did: str) -> t.Optional[RepoState]:
        """Get the state of a repository, or None if it is unknown."""
        return run_flow(self._get_flow(did))

    def save(self, state: RepoState, records: 'Records') -> None:
        """Save the state and changed records together, or nothing at all. A record without a CID is removed."""
        run_flow(self._save_flow(state, records))

    def get_records(self, did: str) -> t.Dict[str, str]:
        """Get the CIDs of the records of a repository by path."""
        return run_flow(self._get_records_flow(did))

    def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get DIDs of active accounts to synchronize whose `retry_at` has come, the earliest first."""
        return run_flow(self._get_due_flow(now, limit))

    def count_waiting(self) -> t.Dict['Reason', int]:
        """Count active accounts to synchronize by reason, those whose `retry_at` has not come included."""
        return run_flow(self._count_waiting_flow())

    def get_cursor(self, source: str) -> t.Optional[int]:
        """Get the position in a stream, or None if none is stored."""
        return run_flow(self._get_cursor_flow(source))

    def set_cursor(self, source: str, cursor: int) -> None:
        """Store the position in a stream."""
        run_flow(self._set_cursor_flow(source, cursor))

    def close(self) -> None:
        """Close the connections to the server, unless they belong to a client that was passed in."""
        if self._own_client is not None:
            self._own_client.close()


class AsyncRedisSyncState(_RedisFlows):
    """Asynchronous counterpart of :class:`RedisSyncState`. Takes a URL or a client of ``redis.asyncio``."""

    def __init__(self, redis: t.Union[str, RedisClient], *, prefix: str = _DEFAULT_PREFIX) -> None:
        client: RedisClient = connect_async(redis) if isinstance(redis, str) else redis
        self._own_client: t.Any = client if isinstance(redis, str) else None
        super().__init__(client, prefix)

    async def get(self, did: str) -> t.Optional[RepoState]:
        """Get the state of a repository, or None if it is unknown."""
        return await run_flow_async(self._get_flow(did))

    async def save(self, state: RepoState, records: 'Records') -> None:
        """Save the state and changed records together, or nothing at all. A record without a CID is removed."""
        await run_flow_async(self._save_flow(state, records))

    async def get_records(self, did: str) -> t.Dict[str, str]:
        """Get the CIDs of the records of a repository by path."""
        return await run_flow_async(self._get_records_flow(did))

    async def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get DIDs of active accounts to synchronize whose `retry_at` has come, the earliest first."""
        return await run_flow_async(self._get_due_flow(now, limit))

    async def count_waiting(self) -> t.Dict['Reason', int]:
        """Count active accounts to synchronize by reason, those whose `retry_at` has not come included."""
        return await run_flow_async(self._count_waiting_flow())

    async def get_cursor(self, source: str) -> t.Optional[int]:
        """Get the position in a stream, or None if none is stored."""
        return await run_flow_async(self._get_cursor_flow(source))

    async def set_cursor(self, source: str, cursor: int) -> None:
        """Store the position in a stream."""
        await run_flow_async(self._set_cursor_flow(source, cursor))

    async def close(self) -> None:
        """Close the connections to the server, unless they belong to a client that was passed in."""
        if self._own_client is not None:
            await self._own_client.aclose()
