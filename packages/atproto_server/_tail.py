"""Reading a numbered sequence of items to its end and then waiting for more."""

import asyncio
import contextlib
import threading
import time
import typing as t
from collections import deque
from itertools import islice

import typing_extensions as te
from atproto_core._effects import Flow, run_flow, run_flow_async

from atproto_server.exceptions import ConsumerTooSlowError, InvalidRequestError

if t.TYPE_CHECKING:
    from atproto_server.context import Context

DEFAULT_POLL_INTERVAL: t.Final = 0.25

_MAX_BLOCKING_WAIT: t.Final = 1.0
_RECENT_COUNT: t.Final = 100
_RECENT_SIZE: t.Final = 1024 * 1024


class Range(t.NamedTuple):
    """Numbers that a source has.

    Attributes:
        first: Number of the oldest item that is kept, or ``last + 1`` when nothing is kept.
        last: The last number that was given to an item, or 0. It never decreases.
    """

    first: int
    last: int


class Item(t.Protocol):
    """Encoded item with its number."""

    @property
    def seq(self) -> int: ...

    @property
    def payload(self) -> bytes: ...


ItemT = t.TypeVar('ItemT', bound=Item)
ItemT_co = t.TypeVar('ItemT_co', bound=Item, covariant=True)


class Source(t.Protocol[ItemT_co]):
    """Where the items come from."""

    def read_flow(self, after: int) -> Flow[t.Sequence[ItemT_co]]:
        """Read the next items in order. It returns at least one if there are any."""
        ...

    def get_range_flow(self) -> Flow[Range]:
        """Get the numbers of the items."""
        ...


class Start(t.NamedTuple):
    """Where a reader starts.

    Attributes:
        position: Number of the last item that the reader has.
        is_outdated: Whether items after the cursor are gone.
    """

    position: int
    is_outdated: bool


class _Recent(t.Generic[ItemT]):
    """The last items of this process, without gaps between them. Readers at the end share them."""

    def __init__(self) -> None:
        self._items: t.Deque[ItemT] = deque()
        self._size = 0

    def add(self, item: ItemT) -> None:
        if self._items and item.seq <= self._items[-1].seq:
            return
        if self._items and item.seq != self._items[-1].seq + 1:
            self._items.clear()
            self._size = 0

        self._items.append(item)
        self._size += len(item.payload)
        while len(self._items) > _RECENT_COUNT or (self._size > _RECENT_SIZE and len(self._items) > 1):
            self._size -= len(self._items.popleft().payload)

    def read(self, after: int) -> t.Sequence[ItemT]:
        if not self._items or after + 1 < self._items[0].seq:
            return ()

        return tuple(islice(self._items, after + 1 - self._items[0].seq, None))


class _TailBase(t.Generic[ItemT]):
    """Position of the end, shared by all readers of one process. Only one of them at a time asks the source for it."""

    def __init__(self, source: Source[ItemT], poll_interval: float) -> None:
        if poll_interval <= 0:
            raise ValueError('poll_interval must be positive')

        self._source = source
        self._poll_interval = poll_interval
        self._changed = threading.Condition()
        self._recent: _Recent[ItemT] = _Recent()
        self._last = 0
        self._next_poll = 0.0

    def push(self, item: ItemT) -> None:
        """Hand an item that the source has stored to the readers."""
        with self._changed:
            self._recent.add(item)
            self._advance(item.seq)

    def wake(self) -> None:
        """Make the readers look for new items at once."""
        with self._changed:
            self._next_poll = 0.0
            self._notify()

    def _advance(self, seq: int) -> None:
        """Tell the readers that everything up to the number can be read. The lock is held."""
        if seq > self._last:
            self._last = seq
            self._notify()

    def _notify(self) -> None:
        """Wake every waiting reader. The lock is held."""
        self._changed.notify_all()

    def _is_poll_due(self) -> bool:
        with self._changed:
            now = time.monotonic()
            if now < self._next_poll:
                return False

            self._next_poll = now + self._poll_interval
            return True

    def _start_flow(self, cursor: t.Optional[int]) -> Flow[Start]:
        available = yield from self._find_range_flow()
        if cursor is None:
            return Start(available.last, is_outdated=False)
        if cursor > available.last:
            raise InvalidRequestError('Cursor in the future.', error='FutureCursor')

        position = max(cursor, 0)
        if position + 1 < available.first:
            return Start(available.first - 1, is_outdated=True)

        return Start(position, is_outdated=False)

    def _find_range_flow(self) -> Flow[Range]:
        available = yield from self._source.get_range_flow()
        with self._changed:
            self._advance(available.last)

        return available

    def _read_flow(self, position: int) -> Flow[t.Sequence[ItemT]]:
        if self._last <= position and self._is_poll_due():
            yield from self._find_range_flow()
        if self._last <= position:
            return ()

        with self._changed:
            recent = self._recent.read(position)
        if recent:
            return recent

        items = yield from self._source.read_flow(position)
        if items and items[0].seq == position + 1:
            return items

        available = yield from self._source.get_range_flow()
        if available.first > position + 1:
            raise ConsumerTooSlowError
        if not items:
            raise RuntimeError(f'The store has item {available.last}, but returned nothing after {position}')

        return items


class Tail(_TailBase[ItemT]):
    """Reads in the thread of the caller."""

    def start(self, cursor: t.Optional[int]) -> Start:
        """Find where to start. Without a cursor it is the end.

        Raises:
            :class:`InvalidRequestError`: The cursor is in the future.
        """
        return run_flow(self._start_flow(cursor))

    def follow(self, position: int, ctx: 'Context[object]') -> t.Iterator[ItemT]:
        """Iterate over the items after a position until the client is gone.

        Raises:
            :class:`ConsumerTooSlowError`: Items were removed before the reader got to them.
        """
        while not ctx.cancelled:
            items = run_flow(self._read_flow(position))
            if not items:
                self._wait(position)

            for item in items:
                if ctx.cancelled:
                    return

                yield item
                position = item.seq

    def _wait(self, position: int) -> None:
        with self._changed:
            if self._last <= position and time.monotonic() < self._next_poll:
                # nothing wakes this thread when its client leaves
                self._changed.wait(min(self._poll_interval, _MAX_BLOCKING_WAIT))


class AsyncTail(_TailBase[ItemT]):
    """Reads in the event loop of the caller."""

    def __init__(self, source: Source[ItemT], poll_interval: float) -> None:
        super().__init__(source, poll_interval)
        self._waiting: t.Set[asyncio.Future[None]] = set()

    async def start(self, cursor: t.Optional[int]) -> Start:
        """Find where to start. Without a cursor it is the end.

        Raises:
            :class:`InvalidRequestError`: The cursor is in the future.
        """
        return await run_flow_async(self._start_flow(cursor))

    async def follow(self, position: int, ctx: 'Context[object]') -> t.AsyncGenerator[ItemT, None]:
        """Iterate over the items after a position until the client is gone.

        Raises:
            :class:`ConsumerTooSlowError`: Items were removed before the reader got to them.
        """
        while not ctx.cancelled:
            items = await run_flow_async(self._read_flow(position))
            if not items:
                await self._wait(position)

            for item in items:
                yield item
                position = item.seq

    async def _wait(self, position: int) -> None:
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        with self._changed:
            if self._last > position or time.monotonic() >= self._next_poll:
                return

            self._waiting.add(future)

        timer = future.get_loop().call_later(self._poll_interval, _finish, future)
        try:
            await future
        finally:
            timer.cancel()
            with self._changed:
                self._waiting.discard(future)

    @te.override
    def _notify(self) -> None:
        for future in self._waiting:
            # an event loop that is closed has no readers
            with contextlib.suppress(RuntimeError):
                future.get_loop().call_soon_threadsafe(_finish, future)

        self._waiting.clear()


def _finish(future: 'asyncio.Future[None]') -> None:
    if not future.done():
        future.set_result(None)
