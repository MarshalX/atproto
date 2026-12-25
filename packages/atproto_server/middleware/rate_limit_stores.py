"""Counters of rate limits."""

import hashlib
import threading
import time
import typing as t
from collections import OrderedDict
from dataclasses import dataclass

import typing_extensions as te
from atproto_core._redis import connect, connect_async

DEFAULT_MAX_KEYS: t.Final = 100_000

_REDIS_PREFIX: t.Final = 'atproto-rate-limit:'
_REDIS_TIMEOUTS: t.Final = {'socket_timeout': 1.0, 'socket_connect_timeout': 1.0}

_CONSUME: t.Final = """
local result = {}
for i, key in ipairs(KEYS) do
    local used = redis.call('INCRBY', key, ARGV[1])
    local left = redis.call('PTTL', key)
    if left < 0 then
        left = tonumber(ARGV[i + 1])
        redis.call('PEXPIRE', key, left)
    end
    result[2 * i - 1] = used
    result[2 * i] = left
end
return result
"""


@dataclass(frozen=True)
class Usage:
    """State of one window after a call.

    Attributes:
        used: Points spent in the window, this call included.
        resets_in: Seconds until the window starts again.
    """

    used: int
    resets_in: float


class RateLimitStore(te.Protocol):
    """Storage of counters. A window starts with the first call of its key."""

    #: Whether :meth:`consume` waits for I/O without being asynchronous.
    is_blocking: bool

    def consume(
        self, key: str, points: int, periods: t.Sequence[int], /
    ) -> t.Union[t.Sequence[Usage], t.Awaitable[t.Sequence[Usage]]]:
        """Add points to every window of a key.

        Args:
            key: Who is counted.
            points: What the call costs.
            periods: Lengths of the windows in seconds.

        Returns:
            State of the windows in the same order.
        """


class MemoryRateLimitStore:
    """Counters of one process. With several processes each of them counts on its own.

    Args:
        max_keys: Number of keys kept for each length of a window. The oldest windows are dropped first.
    """

    is_blocking = False

    def __init__(self, *, max_keys: int = DEFAULT_MAX_KEYS) -> None:
        if max_keys < 1:
            raise ValueError('Store must have room for at least one key')

        self._max_keys = max_keys
        self._lock = threading.Lock()
        self._windows: t.Dict[int, OrderedDict[str, t.Tuple[int, float]]] = {}

    def consume(self, key: str, points: int, periods: t.Sequence[int], /) -> t.List[Usage]:
        """Add points to every window of a key."""
        with self._lock:
            return [self._add(key, points, period, time.monotonic()) for period in periods]

    def _add(self, key: str, points: int, period: int, now: float) -> Usage:
        # windows of equal length end in the order in which they start
        windows = self._windows.setdefault(period, OrderedDict())
        while windows and next(iter(windows.values()))[1] <= now:
            windows.popitem(last=False)

        used, ends_at = windows.get(key, (0, now + period))
        windows[key] = (used + points, ends_at)
        if len(windows) > self._max_keys:
            windows.popitem(last=False)

        # the difference may exceed the period by a rounding error, which callers would round up to a second
        return Usage(used + points, min(period, ends_at - now))


class RedisScripts(te.Protocol):
    """Method used of ``redis.Redis`` and ``redis.asyncio.Redis``."""

    def eval(self, script: str, numkeys: int, /, *keys_and_args: t.Union[str, bytes, int]) -> t.Any: ...


class _RedisStoreBase:
    def __init__(self, client: RedisScripts, prefix: str) -> None:
        self._client = client
        self._prefix = prefix

    def _consume(self, key: str, points: int, periods: t.Sequence[int]) -> t.Any:
        # braces keep the windows of a key on one node of a cluster
        name = f'{self._prefix}{{{hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()}}}'
        keys = [f'{name}:{period}' for period in periods]
        return self._client.eval(_CONSUME, len(keys), *keys, points, *(period * 1000 for period in periods))


class RedisRateLimitStore(_RedisStoreBase):
    """Counters in Redis, shared by all processes. Needs the ``redis`` package: ``pip install "atproto[redis]"``.

    Args:
        redis: URL of the server or a client of the ``redis`` package. With a URL a command may take one second,
            unless the URL has ``socket_timeout``.
        prefix: Prefix of the keys.
    """

    is_blocking = True

    def __init__(self, redis: t.Union[str, RedisScripts], *, prefix: str = _REDIS_PREFIX) -> None:
        super().__init__(connect(redis, **_REDIS_TIMEOUTS) if isinstance(redis, str) else redis, prefix)
        self._is_own_client = isinstance(redis, str)

    def consume(self, key: str, points: int, periods: t.Sequence[int], /) -> t.List[Usage]:
        """Add points to every window of a key."""
        return _parse_usages(self._consume(key, points, periods))

    def close(self) -> None:
        """Close the connections, unless they belong to a client that was passed in."""
        if self._is_own_client:
            t.cast('t.Any', self._client).close()


class AsyncRedisRateLimitStore(_RedisStoreBase):
    """Counterpart of :class:`RedisRateLimitStore` for ``AsyncXrpcServer``. Takes a client of ``redis.asyncio``."""

    is_blocking = False

    def __init__(self, redis: t.Union[str, RedisScripts], *, prefix: str = _REDIS_PREFIX) -> None:
        super().__init__(connect_async(redis, **_REDIS_TIMEOUTS) if isinstance(redis, str) else redis, prefix)
        self._is_own_client = isinstance(redis, str)

    async def consume(self, key: str, points: int, periods: t.Sequence[int], /) -> t.List[Usage]:
        """Add points to every window of a key."""
        return _parse_usages(await self._consume(key, points, periods))

    async def close(self) -> None:
        """Close the connections, unless they belong to a client that was passed in."""
        if self._is_own_client:
            await t.cast('t.Any', self._client).aclose()


def _parse_usages(values: t.Sequence[t.Any]) -> t.List[Usage]:
    return [Usage(int(used), int(left) / 1000) for used, left in zip(values[::2], values[1::2])]
