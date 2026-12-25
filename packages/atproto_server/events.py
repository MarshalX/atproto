"""Numbered log of events behind a subscription, such as a firehose."""

import threading
import time
import typing as t

from atproto_core._effects import Flow, run_flow, run_flow_async
from atproto_core._sqlite import Database
from atproto_core.cbor import decode_dag_multi

from atproto_server._calls import call_application, get_store_kind, is_async_callable
from atproto_server._tail import DEFAULT_POLL_INTERVAL, AsyncTail, Range, Start, Tail
from atproto_server.routing import SUBPROTOCOL_CBOR, get_method
from atproto_server.subscriptions import encode_message

if t.TYPE_CHECKING:
    import os
    import sqlite3

    from atproto_client.models.base import ModelBase
    from atproto_lexicon.method import Subscription, SubscriptionModule

    from atproto_server.context import Context

MessageT = t.TypeVar('MessageT')

_DEFAULT_MEMORY_COUNT: t.Final = 10_000
_PAGE_LENGTH: t.Final = 100
_PAGE_SIZE: t.Final = 1024 * 1024

_INFO_TYPE: t.Final = '#info'
_OUTDATED_INFO: t.Final = {
    'name': 'OutdatedCursor',
    'message': 'Requested cursor exceeded limit. Possibly missing events',
}

_SQLITE_SCHEMA: t.Final = (
    """
    CREATE TABLE event (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at REAL NOT NULL,
        payload BLOB NOT NULL
    )
    """,
    'CREATE INDEX event_created_at ON event (created_at)',
)
_SQLITE_VERSION: t.Final = 1

# events expire in order even if the clock goes back
_INSERT: t.Final = """
    INSERT INTO event (created_at, payload)
    VALUES (max(?, coalesce((SELECT created_at FROM event ORDER BY seq DESC LIMIT 1), 0)), ?)
"""

EventRange = Range


class StoredEvent(t.NamedTuple):
    """Event as a store keeps it.

    Attributes:
        seq: Sequence number.
        payload: Encoded event.
    """

    seq: int
    payload: bytes


class EventStore(t.Protocol):
    """Storage of an :class:`EventLog`.

    Sequence numbers start at 1 and have no gaps. An event must not become visible before the ones with lower numbers,
    or readers miss them. In PostgreSQL a sequence does not guarantee that, but a counter in a locked row does:

    .. code-block:: python

        class PostgresEventStore:
            # CREATE TABLE event (seq bigint PRIMARY KEY, created_at timestamptz DEFAULT now(), payload bytea NOT NULL);
            # CREATE TABLE event_head (last bigint NOT NULL);
            # INSERT INTO event_head VALUES (0);

            def __init__(self, pool: psycopg_pool.ConnectionPool) -> None:
                self._pool = pool

            def append(self, payload: bytes) -> int:
                with self._pool.connection() as connection:
                    head = connection.execute('UPDATE event_head SET last = last + 1 RETURNING last').fetchone()
                    connection.execute('INSERT INTO event (seq, payload) VALUES (%s, %s)', (head[0], payload))
                    return head[0]

            def read(self, after: int, limit: int) -> list[StoredEvent]:
                with self._pool.connection() as connection:
                    query = 'SELECT seq, payload FROM event WHERE seq > %s ORDER BY seq LIMIT %s'
                    return [StoredEvent(*row) for row in connection.execute(query, (after, limit))]

            def get_range(self) -> EventRange:
                with self._pool.connection() as connection:
                    query = 'SELECT coalesce((SELECT min(seq) FROM event), last + 1), last FROM event_head'
                    return EventRange(*connection.execute(query).fetchone())

    Old events may be deleted at any time, the oldest ones first.
    """

    def append(self, payload: bytes) -> int:
        """Store an event and return its sequence number."""
        ...

    def read(self, after: int, limit: int) -> t.Sequence[StoredEvent]:
        """Get the events that follow a number, in order.

        It may return fewer than the limit to save memory, but at least one if there are any.
        """
        ...

    def get_range(self) -> EventRange:
        """Get the numbers of the oldest event that is kept and of the last one that was stored."""
        ...


class AsyncEventStore(t.Protocol):
    """Storage of an :class:`AsyncEventLog`. The rules are those of :class:`EventStore`."""

    async def append(self, payload: bytes) -> int:
        """Store an event and return its sequence number."""
        ...

    async def read(self, after: int, limit: int) -> t.Sequence[StoredEvent]:
        """Get the events that follow a number, in order."""
        ...

    async def get_range(self) -> EventRange:
        """Get the numbers of the oldest event that is kept and of the last one that was stored."""
        ...


AnyEventStore = t.Union[EventStore, AsyncEventStore]


def _check_retention(max_age: t.Optional[float], max_count: t.Optional[int]) -> None:
    if max_age is not None and max_age <= 0:
        raise ValueError('max_age must be positive')
    if max_count is not None and max_count < 1:
        raise ValueError('max_count must be at least 1')


def _limit_page(events: t.Iterable[StoredEvent]) -> t.List[StoredEvent]:
    """Take events until they are too large to hold in memory together."""
    page: t.List[StoredEvent] = []
    size = 0
    for event in events:
        page.append(event)
        size += len(event.payload)
        if size >= _PAGE_SIZE:
            break

    return page


class MemoryEventStore:
    """Events in the memory of one process.

    Numbers start over with the process, and clients that reconnect with an old cursor are refused. Use it for tests.

    Args:
        max_age: Seconds to keep an event.
        max_count: Number of events to keep.
    """

    def __init__(
        self, *, max_age: t.Optional[float] = None, max_count: t.Optional[int] = _DEFAULT_MEMORY_COUNT
    ) -> None:
        _check_retention(max_age, max_count)
        self._max_age = max_age
        self._max_count = max_count

        self._lock = threading.Lock()
        self._events: t.Dict[int, t.Tuple[float, bytes]] = {}
        self._last = 0
        self._newest_time = 0.0

    def append(self, payload: bytes) -> int:
        """Store an event and return its sequence number."""
        with self._lock:
            self._last += 1
            self._newest_time = max(time.time(), self._newest_time)
            self._events[self._last] = (self._newest_time, payload)
            self._remove_old()
            return self._last

    def read(self, after: int, limit: int) -> t.Sequence[StoredEvent]:
        """Get the events that follow a number, in order."""
        with self._lock:
            first = max(after + 1, self._get_first())
            numbers = range(first, min(first + limit, self._last + 1))
            return _limit_page(StoredEvent(seq, self._events[seq][1]) for seq in numbers)

    def get_range(self) -> EventRange:
        """Get the numbers of the oldest event that is kept and of the last one that was stored."""
        with self._lock:
            self._remove_old()
            return EventRange(self._get_first(), self._last)

    def _get_first(self) -> int:
        return self._last - len(self._events) + 1

    def _remove_old(self) -> None:
        oldest_time = 0.0 if self._max_age is None else time.time() - self._max_age
        max_count = len(self._events) if self._max_count is None else self._max_count

        while self._events:
            first = self._get_first()
            if len(self._events) <= max_count and self._events[first][0] >= oldest_time:
                return

            del self._events[first]


class SQLiteEventStore:
    """Events in a SQLite file that threads and processes of one machine share.

    Args:
        path: Path of the file. It is created on first use, readable only by its owner.
        max_age: Seconds to keep an event. Old ones are deleted when a new one is stored.
        max_count: Number of events to keep.
    """

    def __init__(
        self,
        path: t.Union[str, 'os.PathLike[str]'],
        *,
        max_age: t.Optional[float] = None,
        max_count: t.Optional[int] = None,
    ) -> None:
        _check_retention(max_age, max_count)
        self._max_age = max_age
        self._max_count = max_count
        self._database = Database(path, _SQLITE_SCHEMA, _SQLITE_VERSION)

    def append(self, payload: bytes) -> int:
        """Store an event and return its sequence number."""
        with self._database.write() as connection:
            seq = t.cast('int', connection.execute(_INSERT, (time.time(), payload)).lastrowid)
            first = self._get_first(connection, seq)
            if self._max_count is not None:
                first = max(first, seq - self._max_count + 1)

            connection.execute('DELETE FROM event WHERE seq < ?', (first,))
            return seq

    def read(self, after: int, limit: int) -> t.Sequence[StoredEvent]:
        """Get the events that follow a number, in order."""
        with self._database.connect() as connection:
            rows = connection.execute(
                'SELECT seq, payload FROM event WHERE seq > ? ORDER BY seq LIMIT ?', (after, limit)
            )
            return _limit_page(StoredEvent(seq, payload) for seq, payload in rows)

    def get_range(self) -> EventRange:
        """Get the numbers of the oldest event that is kept and of the last one that was stored."""
        with self._database.connect() as connection:
            row = connection.execute("SELECT seq FROM sqlite_sequence WHERE name = 'event'").fetchone()
            last = 0 if row is None else row[0]
            return EventRange(self._get_first(connection, last), last)

    def _get_first(self, connection: 'sqlite3.Connection', last: int) -> int:
        oldest_time = 0.0 if self._max_age is None else time.time() - self._max_age
        row = connection.execute(
            'SELECT seq FROM event WHERE created_at >= ? AND seq <= ? ORDER BY created_at, seq LIMIT 1',
            (oldest_time, last),
        ).fetchone()
        return last + 1 if row is None else row[0]

    def close(self) -> None:
        """Close the file. It opens again on the next use."""
        self._database.close()


class _Source:
    """Events of a store of either kind."""

    def __init__(self, store: AnyEventStore) -> None:
        self._store = store
        self._is_async = get_store_kind(store, MemoryEventStore)

    def append_flow(self, payload: bytes) -> Flow[int]:
        seq: int = yield from call_application(self._store.append, payload, is_async=self._is_async)
        return seq

    def read_flow(self, after: int) -> Flow[t.Sequence[StoredEvent]]:
        events: t.Sequence[StoredEvent] = yield from call_application(
            self._store.read, after, _PAGE_LENGTH, is_async=self._is_async
        )
        return events

    def get_range_flow(self) -> Flow[EventRange]:
        found: EventRange = yield from call_application(self._store.get_range, is_async=self._is_async)
        return found


class _Codec(t.Generic[MessageT]):
    """Turns messages of a subscription into the payloads of a store and back."""

    def __init__(self, module: 'SubscriptionModule[t.Any, MessageT]') -> None:
        self._method = t.cast('Subscription[t.Any, MessageT]', get_method(module))

    def encode(self, message: MessageT) -> bytes:
        payload = encode_message(message, self._method.nsid, SUBPROTOCOL_CBOR)
        assert isinstance(payload, bytes)

        header, body = decode_dag_multi(payload)
        if header.get('t') not in self._method.messages or 'seq' not in body:
            raise ValueError(f'{type(message).__name__} is not an event of {self._method.nsid}')

        return payload

    def decode(self, event: StoredEvent) -> MessageT:
        header, body = decode_dag_multi(event.payload)
        return self._create(header['t'], {**body, 'seq': event.seq})

    def get_info(self, start: Start) -> t.Optional[MessageT]:
        """Get the message that tells the client about missed events, if the lexicon has one."""
        if not start.is_outdated or _INFO_TYPE not in self._method.messages:
            return None

        return self._create(_INFO_TYPE, _OUTDATED_INFO)

    def _create(self, message_type: str, body: t.Mapping[str, t.Any]) -> MessageT:
        model = t.cast('t.Type[ModelBase]', self._method.messages[message_type])
        return t.cast('MessageT', model.model_validate(dict(body)))


class EventLog(t.Generic[MessageT]):
    """Log of the events of a subscription.

    .. code-block:: python

        log = EventLog(models.ComAtprotoSyncSubscribeRepos, SQLiteEventStore('events.db', max_age=3 * 24 * 3600))


        @server.subscription(models.ComAtprotoSyncSubscribeRepos)
        def subscribe_repos(params, ctx):
            return log.subscribe(params.cursor, ctx)

    A subscriber gets the events after its cursor and then new ones, each of them once and in order. It holds one page
    of events in memory, no matter how far behind it is.

    Args:
        module: Lexicon module of the subscription. Its events have a ``seq`` field.
        store: Where to keep the events.
        poll_interval: Seconds between checks for events of other processes. Those of this process arrive at once.

    Raises:
        :class:`TypeError`: The store is asynchronous.
    """

    def __init__(
        self,
        module: 'SubscriptionModule[t.Any, MessageT]',
        store: EventStore,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> None:
        if is_async_callable(store.append):
            raise TypeError(f'{type(store).__name__} is asynchronous, which needs AsyncEventLog')

        self._codec = _Codec(module)
        self._source = _Source(store)
        self._tail: Tail[StoredEvent] = Tail(self._source, poll_interval)

    def append(self, message: MessageT) -> int:
        """Store an event and wake the subscribers.

        Args:
            message: Event with any ``seq``. Subscribers get the assigned one.

        Returns:
            :obj:`int`: Sequence number.

        Raises:
            :class:`ValueError`: The message is not an event of the subscription.
        """
        payload = self._codec.encode(message)
        seq = run_flow(self._source.append_flow(payload))
        self._tail.push(StoredEvent(seq, payload))
        return seq

    def subscribe(self, cursor: t.Optional[int], ctx: 'Context[object]') -> t.Iterator[MessageT]:
        """Iterate over the events until the client is gone.

        Args:
            cursor: Number of the last event that the client has. Without it, only new events are sent.
            ctx: Context of the subscription.

        Raises:
            :class:`InvalidRequestError`: The cursor is in the future.
            :class:`ConsumerTooSlowError`: Events were removed before the client got to them.
        """
        start = self._tail.start(cursor)
        info = self._codec.get_info(start)
        if info is not None:
            yield info

        for event in self._tail.follow(start.position, ctx):
            yield self._codec.decode(event)

    def wake(self) -> None:
        """Check for events of other processes now. Call it on a notification of the database, from any thread."""
        self._tail.wake()


class AsyncEventLog(t.Generic[MessageT]):
    """Log of the events of a subscription for an asynchronous server.

    .. code-block:: python

        log = AsyncEventLog(models.ComAtprotoSyncSubscribeRepos, SQLiteEventStore('events.db', max_age=3 * 24 * 3600))


        @server.subscription(models.ComAtprotoSyncSubscribeRepos)
        def subscribe_repos(params, ctx):
            return log.subscribe(params.cursor, ctx)

    A subscriber gets the events after its cursor and then new ones, each of them once and in order. It holds one page
    of events in memory, no matter how far behind it is.

    Args:
        module: Lexicon module of the subscription. Its events have a ``seq`` field.
        store: Where to keep the events. A synchronous store runs in threads.
        poll_interval: Seconds between checks for events of other processes. Those of this process arrive at once.
    """

    def __init__(
        self,
        module: 'SubscriptionModule[t.Any, MessageT]',
        store: AnyEventStore,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> None:
        self._codec = _Codec(module)
        self._source = _Source(store)
        self._tail: AsyncTail[StoredEvent] = AsyncTail(self._source, poll_interval)

    async def append(self, message: MessageT) -> int:
        """Store an event and wake the subscribers.

        Args:
            message: Event with any ``seq``. Subscribers get the assigned one.

        Returns:
            :obj:`int`: Sequence number.

        Raises:
            :class:`ValueError`: The message is not an event of the subscription.
        """
        payload = self._codec.encode(message)
        seq = await run_flow_async(self._source.append_flow(payload))
        self._tail.push(StoredEvent(seq, payload))
        return seq

    async def subscribe(self, cursor: t.Optional[int], ctx: 'Context[object]') -> t.AsyncGenerator[MessageT, None]:
        """Iterate over the events until the client is gone.

        Args:
            cursor: Number of the last event that the client has. Without it, only new events are sent.
            ctx: Context of the subscription.

        Raises:
            :class:`InvalidRequestError`: The cursor is in the future.
            :class:`ConsumerTooSlowError`: Events were removed before the client got to them.
        """
        start = await self._tail.start(cursor)
        info = self._codec.get_info(start)
        if info is not None:
            yield info

        events = self._tail.follow(start.position, ctx)
        try:
            async for event in events:
                yield self._codec.decode(event)
        finally:
            await events.aclose()

    def wake(self) -> None:
        """Check for events of other processes now. Call it on a notification of the database, from any thread."""
        self._tail.wake()
