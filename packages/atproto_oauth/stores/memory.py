import threading
import time
import typing as t

V = t.TypeVar('V')


class MemoryStore(t.Generic[V]):
    """In-memory storage. Thread-safe.

    Warning:
        The content is lost on restart and is not shared between processes.

    Args:
        ttl: Seconds a value is kept for.
        max_size: Number of values to keep. The oldest are dropped first.
    """

    def __init__(self, ttl: t.Optional[float] = None, max_size: t.Optional[int] = None) -> None:
        self._ttl = ttl
        self._max_size = max_size
        self._lock = threading.Lock()
        self._values: t.Dict[str, t.Tuple[float, V]] = {}

    def get(self, key: str) -> t.Optional[V]:
        """Return the value of the key, or :obj:`None` when there is none."""
        with self._lock:
            item = self._values.get(key)
            if item is None:
                return None

            stored_at, value = item
            if self._ttl is not None and time.monotonic() - stored_at > self._ttl:
                del self._values[key]
                return None

            return value

    def set(self, key: str, value: V) -> None:
        """Store the value in place of the previous one of the key."""
        with self._lock:
            now = time.monotonic()
            self._values.pop(key, None)
            self._values[key] = (now, value)

            # values are ordered by the time they were set, so the expired and the oldest ones come first
            for oldest_key, (stored_at, _) in list(self._values.items()):
                expired = self._ttl is not None and now - stored_at > self._ttl
                over_size = self._max_size is not None and len(self._values) > self._max_size
                if not expired and not over_size:
                    break

                del self._values[oldest_key]

    def delete(self, key: str) -> None:
        """Delete the key, if there is one."""
        with self._lock:
            self._values.pop(key, None)
