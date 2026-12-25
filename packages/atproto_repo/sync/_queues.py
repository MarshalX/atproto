import heapq
import threading
import typing as t

from atproto_repo.sync._messages import Commit, Sync
from atproto_repo.verify import Verified


class Queue:
    """Verified events that wait for the repository to be fetched."""

    def __init__(self, max_size: int) -> None:
        self._max_size = max_size
        self._size = 0
        self.items: t.List[t.Tuple[t.Union[Commit, Sync], Verified]] = []
        self.overflowed = False

    def add(self, event: t.Union[Commit, Sync], verified: Verified) -> None:
        self._size += len(event.blocks)
        if self._size > self._max_size:
            self.overflow()
        if not self.overflowed:
            self.items.append((event, verified))

    def overflow(self) -> None:
        """Give up the events: the repository has to be fetched again."""
        self.overflowed = True
        self.items.clear()


class Unverified:
    """Events that wait for the signing keys of their repositories. Thread-safe.

    Args:
        max_size: Limit of the size of the events of one repository. Over a limit its events are forgotten,
            which leaves it with a gap.
        max_total_size: Limit of the size of all events.
    """

    def __init__(self, max_size: int, max_total_size: int) -> None:
        self._max_size = max_size
        self._max_total_size = max_total_size
        self._lock = threading.Lock()
        self._events: t.Dict[str, t.List[t.Union[Commit, Sync]]] = {}
        self._sizes: t.Dict[str, int] = {}
        self._total_size = 0
        self._retry_at: t.Dict[str, float] = {}

    def __contains__(self, did: str) -> bool:
        return did in self._events

    @property
    def dids(self) -> t.List[str]:
        with self._lock:
            return list(self._events)

    def get(self, did: str) -> t.List[t.Union[Commit, Sync]]:
        return self._events.get(did, [])

    def add(self, did: str, event: t.Union[Commit, Sync]) -> bool:
        """Keep an event, or forget all of the repository if that is too much.

        Returns:
            Whether the event is kept.
        """
        with self._lock:
            size = self._sizes.get(did, 0) + len(event.blocks)
            total_size = self._total_size + len(event.blocks)
            if size > self._max_size or total_size > self._max_total_size:
                self._forget(did)
                return False

            self._events.setdefault(did, []).append(event)
            self._sizes[did] = size
            self._total_size = total_size
            return True

    def postpone(self, did: str, retry_at: float) -> None:
        """Note when to look up the key of a repository again, if it has events here."""
        with self._lock:
            if did in self._events:
                self._retry_at[did] = retry_at

    def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get repositories whose key may be looked up again, the earliest first."""
        with self._lock:
            due = heapq.nsmallest(limit, ((time, did) for did, time in self._retry_at.items() if time <= now))

        return [did for _, did in due]

    def forget(self, did: str) -> None:
        with self._lock:
            self._forget(did)

    def _forget(self, did: str) -> None:
        self._events.pop(did, None)
        self._retry_at.pop(did, None)
        self._total_size -= self._sizes.pop(did, 0)
