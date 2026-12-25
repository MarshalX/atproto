"""In-memory stand-in for the commands and scripts the Redis storage uses."""

import threading
import time
import typing as t

from atproto_oauth.stores import redis as redis_storage


class FakeRedis:
    def __init__(self, decode_responses: bool = False) -> None:
        self.decode_responses = decode_responses
        self.values: t.Dict[str, t.Tuple[bytes, t.Optional[float]]] = {}
        #: Called before a script runs, as if another client got there first.
        self.before_script: t.Optional[t.Callable[[], None]] = None
        self._lock = threading.RLock()
        self._scripts: t.Dict[str, t.Callable[..., int]] = {
            redis_storage._COMPARE_AND_SET: self._compare_and_set,
            redis_storage._ACQUIRE: self._acquire,
            redis_storage._RENEW: self._renew,
        }

    def get_raw(self, name: str) -> t.Optional[bytes]:
        with self._lock:
            value, expires_at = self.values.get(name, (None, None))
            if expires_at is not None and expires_at <= time.monotonic():
                del self.values[name]
                return None

            return value

    def get(self, name: str) -> t.Union[bytes, str, None]:
        value = self.get_raw(name)
        return value.decode('UTF-8') if self.decode_responses and value is not None else value

    def set(self, name: str, value: bytes, *, px: t.Optional[int] = None) -> bool:
        with self._lock:
            self.values[name] = (value, None if px is None else time.monotonic() + px / 1000)

        return True

    def delete(self, *names: str) -> int:
        with self._lock:
            return sum(self.values.pop(name, None) is not None for name in names)

    def eval(self, script: str, numkeys: int, *keys_and_args: t.Union[str, bytes, int]) -> int:
        assert numkeys == 1
        before_script, self.before_script = self.before_script, None
        if before_script is not None:
            before_script()

        key, *args = keys_and_args
        with self._lock:
            return self._scripts[script](
                key, *(str(arg).encode() if not isinstance(arg, bytes) else arg for arg in args)
            )

    def _compare_and_set(self, key: str, expected: bytes, value: bytes) -> int:
        stored = self.get_raw(key)
        if stored == value or (stored is None and not value):
            return 1

        if stored != expected:
            return 0

        if value:
            self.set(key, value)
        else:
            self.delete(key)

        return 1

    def _acquire(self, key: str, owner: bytes, milliseconds: bytes) -> int:
        if self.get_raw(key) is None:
            self.set(key, owner, px=int(milliseconds))
            return 1

        return int(self.get_raw(key) == owner)

    def _renew(self, key: str, owner: bytes, milliseconds: bytes) -> int:
        if self.get_raw(key) != owner:
            return 0

        self.set(key, owner, px=int(milliseconds))
        return 1


class AsyncFakeRedis:
    def __init__(self, redis: FakeRedis) -> None:
        self._redis = redis

    async def get(self, name: str) -> t.Union[bytes, str, None]:
        return self._redis.get(name)

    async def set(self, name: str, value: bytes, *, px: t.Optional[int] = None) -> bool:
        return self._redis.set(name, value, px=px)

    async def delete(self, *names: str) -> int:
        return self._redis.delete(*names)

    async def eval(self, script: str, numkeys: int, *keys_and_args: t.Union[str, bytes, int]) -> int:
        return self._redis.eval(script, numkeys, *keys_and_args)
