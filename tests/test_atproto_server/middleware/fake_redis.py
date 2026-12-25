"""In-memory stand-in for the script of the rate limit store."""

import time
import typing as t

from atproto_server.middleware import rate_limit_stores


class FakeRedis:
    def __init__(self) -> None:
        self.counters: t.Dict[str, t.Tuple[int, float]] = {}
        self.failure: t.Optional[Exception] = None

    def eval(self, script: str, numkeys: int, /, *keys_and_args: t.Union[str, bytes, int]) -> t.List[int]:
        assert script == rate_limit_stores._CONSUME
        if self.failure is not None:
            raise self.failure

        keys = [str(key) for key in keys_and_args[:numkeys]]
        points, *periods = (int(value) for value in keys_and_args[numkeys:])
        assert len({key[key.index('{') : key.index('}')] for key in keys}) == 1

        result: t.List[int] = []
        for key, period in zip(keys, periods):
            used, ends_at = self.counters.get(key, (0, 0.0))
            now = time.monotonic()
            if ends_at <= now:
                used, ends_at = 0, now + period / 1000

            self.counters[key] = (used + points, ends_at)
            result += [used + points, int((ends_at - now) * 1000)]

        return result


class AsyncFakeRedis:
    def __init__(self, redis: FakeRedis) -> None:
        self._redis = redis

    async def eval(self, script: str, numkeys: int, /, *keys_and_args: t.Union[str, bytes, int]) -> t.List[int]:
        return self._redis.eval(script, numkeys, *keys_and_args)
