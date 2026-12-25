import typing as t
from collections import deque
from dataclasses import dataclass

C = t.TypeVar('C')

_MAX_SIZE: t.Final = 64 * 1024 * 1024
_MAX_UNCONFIRMED: t.Final = 50_000


@dataclass(frozen=True)
class Delivery(t.Generic[C]):
    """One message of a source."""

    position: int
    did: t.Optional[str] = None  #: None if there is nothing to handle.
    changes: t.Optional[C] = None  #: Context manager that gives the events and ends when they are handled.
    size: int = 0  #: Bytes that the message holds in memory.


@dataclass
class _Entry:
    position: int
    is_finished: bool


class Schedule(t.Generic[C]):
    """Decides what to handle next: one delivery of an account at a time, in the order of arrival.

    It is not thread-safe.
    """

    def __init__(self, max_pending: int) -> None:
        self._max_pending = max_pending
        self._pending = 0
        self._size = 0
        self._ready: t.Deque[Delivery[C]] = deque()
        self._waiting: t.Dict[str, t.Deque[Delivery[C]]] = {}
        self._entries: t.Deque[_Entry] = deque()
        self._unfinished: t.Dict[int, _Entry] = {}
        self._cursor: t.Optional[int] = None

    @property
    def has_room(self) -> bool:
        """Whether to read more. A single slow account must not make the list of finished deliveries endless."""
        return self._pending < self._max_pending and self._size < _MAX_SIZE and len(self._entries) < _MAX_UNCONFIRMED

    @property
    def has_ready(self) -> bool:
        return bool(self._ready)

    @property
    def cursor(self) -> t.Optional[int]:
        """Get the position of the last delivery up to which all are finished, in the order of arrival.

        The highest position would not do: a single one that is far ahead would skip everything until then.
        """
        return self._cursor

    def begin(self, cursor: t.Optional[int]) -> None:
        """Set the position to stay at until a delivery is finished. None is the one before the first delivery."""
        self._cursor = cursor

    def add(self, delivery: Delivery[C]) -> None:
        if self._cursor is None:
            self._cursor = delivery.position - 1

        entry = _Entry(delivery.position, is_finished=delivery.did is None)
        self._entries.append(entry)
        if delivery.did is None:
            self._advance()
            return

        self._unfinished[id(delivery)] = entry
        self._pending += 1
        self._size += delivery.size

        waiting = self._waiting.get(delivery.did)
        if waiting is None:
            self._waiting[delivery.did] = deque()
            self._ready.append(delivery)
        else:
            waiting.append(delivery)

    def take(self) -> Delivery[C]:
        return self._ready.popleft()

    def finish(self, delivery: Delivery[C]) -> None:
        """Mark a taken delivery as handled, which makes the next one of the account ready."""
        did = t.cast('str', delivery.did)
        waiting = self._waiting[did]
        if waiting:
            self._ready.append(waiting.popleft())
        else:
            del self._waiting[did]

        self._pending -= 1
        self._size -= delivery.size
        self._unfinished.pop(id(delivery)).is_finished = True
        self._advance()

    def _advance(self) -> None:
        while self._entries and self._entries[0].is_finished:
            self._cursor = self._entries.popleft().position
