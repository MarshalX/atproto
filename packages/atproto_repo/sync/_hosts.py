import threading
import time
import typing as t
from dataclasses import dataclass

_FIRST_DELAY: t.Final = 10.0
_MAX_DELAY: t.Final = 3600.0
_MAX_FAILING_HOSTS: t.Final = 10_000

BUSY_WAIT: t.Final = 1.0


def backoff(failures: int, first_delay: float) -> float:
    """Get the seconds to wait after a number of failures in a row: twice as long each time, up to an hour."""
    return min(first_delay * 2.0 ** min(failures - 1, 30), _MAX_DELAY)


@dataclass(frozen=True)
class _Failure:
    count: int
    until: float


class Hosts:
    """Limits of the requests to each host. Thread-safe.

    Args:
        max_per_host: Number of requests to one host at a time.
    """

    def __init__(self, max_per_host: int) -> None:
        self._max_per_host = max_per_host
        self._lock = threading.Lock()
        self._active: t.Dict[str, int] = {}
        self._failures: t.Dict[str, _Failure] = {}

    def enter(self, host: str) -> float:
        """Take a slot of the host.

        Returns:
            0 if the slot is taken, else the seconds after which to try again.
        """
        with self._lock:
            failure = self._failures.get(host)
            remaining = 0.0 if failure is None else failure.until - time.time()
            if remaining > 0:
                return remaining

            active = self._active.get(host, 0)
            if active >= self._max_per_host:
                return BUSY_WAIT

            self._active[host] = active + 1
            return 0.0

    def leave(self, host: str) -> None:
        with self._lock:
            active = self._active[host] - 1
            if active:
                self._active[host] = active
            else:
                del self._active[host]

    def succeeded(self, host: str) -> None:
        with self._lock:
            self._failures.pop(host, None)

    def failed(self, host: str, retry_after: t.Optional[float]) -> None:
        with self._lock:
            previous = self._failures.pop(host, None)
            count = 1 if previous is None else previous.count + 1
            delay = max(backoff(count, _FIRST_DELAY), min(retry_after or 0.0, _MAX_DELAY))
            self._failures[host] = _Failure(count, time.time() + delay)

            if len(self._failures) > _MAX_FAILING_HOSTS:
                del self._failures[next(iter(self._failures))]
