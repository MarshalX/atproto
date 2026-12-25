"""Thread-safe state that callers cannot make grow."""

import math
import threading
import time
import typing as t
from collections import OrderedDict

ValueT = t.TypeVar('ValueT')

_SECONDS_PER_MINUTE: t.Final = 60


class ExpiringMap(t.Generic[ValueT]):
    """Map that drops expired entries and, when it is full, the least recently used ones."""

    def __init__(self, max_entries: int) -> None:
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, t.Tuple[ValueT, float]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, key: str) -> t.Optional[ValueT]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None

            value, expires_at = entry
            if expires_at <= time.monotonic():
                del self._entries[key]
                return None

            self._entries.move_to_end(key)
            return value

    def set(self, key: str, value: ValueT, ttl: float = math.inf) -> None:
        with self._lock:
            self._entries[key] = (value, time.monotonic() + ttl)
            self._entries.move_to_end(key)

            if len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)


class Budget:
    """Number of actions allowed per minute. What is not used accumulates up to one minute's worth."""

    def __init__(self, per_minute: int) -> None:
        self._capacity = per_minute
        self._available = float(per_minute)
        self._updated_at = time.monotonic()
        self._lock = threading.Lock()

    def spend(self) -> bool:
        """Take one action. Returns whether it is allowed."""
        with self._lock:
            now = time.monotonic()
            restored = (now - self._updated_at) * self._capacity / _SECONDS_PER_MINUTE
            self._available = min(self._capacity, self._available + restored)
            self._updated_at = now

            if self._available < 1:
                return False

            self._available -= 1
            return True
