"""In-memory stand-in for the commands and the script the Redis storage uses."""

import json
import typing as t

from atproto_repo.sync import redis as redis_storage

_Raw = t.Union[bytes, str]


class FakeRedis:
    def __init__(self, decode_responses: bool = False) -> None:
        self._decode_responses = decode_responses
        self._values: t.Dict[str, str] = {}
        self._hashes: t.Dict[str, t.Dict[str, str]] = {}
        self._scores: t.Dict[str, t.Dict[str, float]] = {}
        self.closed = False

    def _encode(self, value: str) -> _Raw:
        return value if self._decode_responses else value.encode()

    def get(self, name: str, /) -> t.Optional[_Raw]:
        value = self._values.get(name)
        return None if value is None else self._encode(value)

    def set(self, name: str, value: t.Union[str, int], /) -> bool:
        self._values[name] = str(value)
        return True

    def hgetall(self, name: str, /) -> t.Dict[_Raw, _Raw]:
        return {self._encode(key): self._encode(value) for key, value in self._hashes.get(name, {}).items()}

    def hvals(self, name: str, /) -> t.List[_Raw]:
        return [self._encode(value) for value in self._hashes.get(name, {}).values()]

    def zrangebyscore(
        self, name: str, min: str, max: float, /, start: t.Optional[int] = None, num: t.Optional[int] = None
    ) -> t.List[_Raw]:
        assert min == '-inf'
        assert start == 0
        assert num is not None
        found = sorted((score, member) for member, score in self._scores.get(name, {}).items() if score <= max)
        return [self._encode(member) for _, member in found[:num]]

    def eval(self, script: str, numkeys: int, /, *keys_and_args: str) -> int:
        assert (script, numkeys) == (redis_storage._SAVE, 4)
        state_key, records_key, due_key, reasons_key, did, state, retry_at, records, reason = keys_and_args

        self._values[state_key] = state
        stored = self._hashes.setdefault(records_key, {})
        for path, cid in json.loads(records).items():
            if cid:
                stored[path] = cid
            else:
                stored.pop(path, None)

        scores = self._scores.setdefault(due_key, {})
        reasons = self._hashes.setdefault(reasons_key, {})
        if retry_at:
            scores[did] = float(retry_at)
            reasons[did] = reason
        else:
            scores.pop(did, None)
            reasons.pop(did, None)

        return 1

    def close(self) -> None:
        self.closed = True


class AsyncFakeRedis:
    def __init__(self, redis: FakeRedis) -> None:
        self._redis = redis

    async def get(self, name: str, /) -> t.Optional[_Raw]:
        return self._redis.get(name)

    async def set(self, name: str, value: t.Union[str, int], /) -> bool:
        return self._redis.set(name, value)

    async def hgetall(self, name: str, /) -> t.Dict[_Raw, _Raw]:
        return self._redis.hgetall(name)

    async def hvals(self, name: str, /) -> t.List[_Raw]:
        return self._redis.hvals(name)

    async def zrangebyscore(
        self, name: str, min: str, max: float, /, start: t.Optional[int] = None, num: t.Optional[int] = None
    ) -> t.List[_Raw]:
        return self._redis.zrangebyscore(name, min, max, start, num)

    async def eval(self, script: str, numkeys: int, /, *keys_and_args: str) -> int:
        return self._redis.eval(script, numkeys, *keys_and_args)

    async def aclose(self) -> None:
        self._redis.close()
