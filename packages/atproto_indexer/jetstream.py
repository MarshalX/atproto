import contextlib
import hashlib
import re
import typing as t
from datetime import datetime, timedelta, timezone

import typing_extensions as te
from atproto_client import models
from atproto_client.models.base import ModelBase
from atproto_client.models.dot_dict import DotDict
from atproto_core._effects import run_flow, run_flow_async
from atproto_core.cid import CID
from atproto_jetstream import AsyncJetstreamClient, JetstreamClient
from atproto_jetstream.jetstream import SubscribeEventsMessage
from atproto_repo.sync.events import AccountEvent, IdentityEvent, RecordEvent

from atproto_indexer._connection import (
    AnyCursorStore,
    AsyncConnection,
    AsyncDelivery,
    Connection,
    Cursor,
    Events,
    ReconnectingMixin,
    SyncDelivery,
    check_sync_store,
    logger,
    run_client,
    run_client_async,
    to_async_changes,
)
from atproto_indexer._data import decode_json_value

DEFAULT_JETSTREAM: t.Final = 'wss://jetstream.us-east.bsky.network/xrpc'

_MAX_COLLECTIONS: t.Final = 100
_ACTIONS: t.Final = frozenset({'create', 'update', 'delete'})

_Messages = models.NetworkBskyJetstreamSubscribeEvents
_Params = models.NetworkBskyJetstreamSubscribeEvents.ParamsDict
_Event = t.Union[_Messages.Account, _Messages.Commit, _Messages.Identity, _Messages.Sync]

_FRACTION: t.Final = re.compile(r'\.(\d+)')
_EPOCH: t.Final = datetime(1970, 1, 1, tzinfo=timezone.utc)
_MIN_TIME: t.Final = 10**15  # lower cursors are numbers of events
_OVERLAP: t.Final = 10_000_000  # each instance notes its own time of an event
_MAX_KNOWN: t.Final = 100_000  # more than all of the network does within the overlap


def _to_microseconds(time: datetime) -> int:
    return (time - _EPOCH) // timedelta(microseconds=1)


def _parse_time(value: str) -> datetime:
    # before Python 3.11 only 3 or 6 digits are accepted
    value = _FRACTION.sub(lambda match: f'.{match[1][:6]:0<6}', value.replace('Z', '+00:00'))
    time = datetime.fromisoformat(value)
    if time.tzinfo is None:
        raise ValueError(f'Time without an offset: {value}')

    return time


def _get_identity(message: _Event) -> t.Tuple[object, ...]:
    """Get what an event has in common with its repetition, also by another instance."""
    if isinstance(message, _Messages.Commit):
        return message.did, message.rev, message.collection, message.rkey, message.operation
    if isinstance(message, _Messages.Identity):
        return message.did, message.identity.time, message.identity.handle
    if isinstance(message, _Messages.Account):
        return message.did, message.account.time, message.account.active, message.account.status

    return message.did, message.sync.rev, message.sync.time


class _Replay:
    """Tells which events a new connection repeats.

    Only its beginning is dropped, as long as the events are known. From the first unknown one on everything passes,
    also what is known, so that what is handled is always a piece of the history in order, up to its end.
    """

    def __init__(self) -> None:
        self._known: t.Dict[bytes, None] = {}
        self._repeated: t.Dict[bytes, None] = {}
        self._is_beginning = False

    def begin(self) -> None:
        """Note that the next event comes from a new connection."""
        self._repeated = {}
        self._is_beginning = True

    def is_repeated(self, message: _Event) -> bool:
        key = hashlib.sha256(repr(_get_identity(message)).encode()).digest()
        if self._is_beginning and key in self._known:
            self._repeated[key] = None
            return True

        if self._is_beginning:
            # the later events have to come again, even if this connection is lost before them
            self._known = self._repeated
            self._is_beginning = False

        self._known[key] = None
        if len(self._known) > _MAX_KNOWN:
            del self._known[next(iter(self._known))]

        return False


class _TimedMixin(ReconnectingMixin):
    """Continues at a time. Instances behind one URL number their events differently, but agree on the time."""

    def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(*args, **kwargs)
        self._replay = _Replay()

    @te.override
    def _handle_websocket_error_or_stop(self, exception: Exception) -> bool:
        self._replay.begin()
        return super()._handle_websocket_error_or_stop(exception)

    def is_repeated(self, message: _Event) -> bool:
        return self._replay.is_repeated(message)

    def get_position(self, message: _Event) -> int:
        return _to_microseconds(_parse_time(message.witnessed_at or message.time))

    def resume(self, position: t.Optional[int]) -> None:
        """Set where the next connection begins. None is the live stream."""
        if position is not None:
            self._params = {**(self._params or {}), 'cursor': max(position - _OVERLAP, _MIN_TIME)}

    def _track_cursor(self, seq: int) -> None:
        """Do not skip events with lower numbers, which may be new ones of another instance."""


class _NumberedMixin(ReconnectingMixin):
    """Continues at a number, which is how the archive is read. The client keeps it."""

    def is_repeated(self, message: _Event) -> bool:
        return False

    def get_position(self, message: _Event) -> int:
        return message.seq

    def resume(self, position: t.Optional[int]) -> None:
        pass


class _Client(_TimedMixin, JetstreamClient):
    pass


class _AsyncClient(_TimedMixin, AsyncJetstreamClient):
    pass


class _ArchiveClient(_NumberedMixin, JetstreamClient):
    pass


class _AsyncArchiveClient(_NumberedMixin, AsyncJetstreamClient):
    pass


_AnyClient = t.Union[_Client, _ArchiveClient]
_AnyAsyncClient = t.Union[_AsyncClient, _AsyncArchiveClient]


def _to_raw_record(record: object) -> t.Optional[t.Dict[str, t.Any]]:
    """Undo the parsing of a record, which is too lenient to tell whether the record is valid."""
    if isinstance(record, DotDict):
        return record.to_dict()
    if isinstance(record, ModelBase):
        return record.model_dump(by_alias=True, exclude_unset=True)

    return None


def _to_record_event(message: _Messages.Commit) -> t.Optional[RecordEvent]:
    if message.operation not in _ACTIONS:
        return None

    return RecordEvent(
        did=message.did,
        rev=message.rev,
        action=t.cast('t.Literal["create", "update", "delete"]', message.operation),
        collection=message.collection,
        rkey=message.rkey,
        cid=None if message.cid is None else CID(message.cid),
        record=decode_json_value(_to_raw_record(message.record)),
    )


def _get_events(message: SubscribeEventsMessage) -> Events:
    if isinstance(message, _Messages.Identity):
        return [IdentityEvent(message.did, message.identity.handle)]
    if isinstance(message, _Messages.Account):
        return [AccountEvent(message.did, message.account.active, message.account.status)]
    if isinstance(message, _Messages.Commit):
        try:
            event = _to_record_event(message)
        except ValueError:
            event = None

        if event is not None:
            return [event]

        logger.warning('Passed over a malformed event of %s at %s', message.did, message.seq)

    return []


class _Message(t.NamedTuple):
    position: int
    did: t.Optional[str]
    events: Events
    size: int


def _read(message: SubscribeEventsMessage, client: t.Union[_TimedMixin, _NumberedMixin]) -> t.Optional[_Message]:
    if isinstance(message, _Messages.Info):
        logger.warning('Jetstream says: %s %s', message.name, message.message)
        return None

    try:
        position = client.get_position(message)
    except ValueError as e:
        logger.warning('Passed over an event of %s with a malformed time: %s', message.did, e)
        return None

    if client.is_repeated(message):
        return None

    events = _get_events(message)
    size = len(repr(events))  # the archive has no frames to take it from
    return _Message(position, message.did if events else None, events, size)


class _JetstreamConnection(Connection):
    def __init__(self, client: _AnyClient, cursor: Cursor) -> None:
        self._client = client
        self._cursor = cursor
        self._is_stopped = False

    @te.override
    def load_cursor(self) -> t.Optional[int]:
        return run_flow(self._cursor.load_flow())

    @te.override
    def receive(self, cursor: t.Optional[int], emit: t.Callable[[SyncDelivery], None]) -> None:
        def on_message(message: SubscribeEventsMessage) -> None:
            item = _read(message, self._client)
            if item is not None:
                emit(SyncDelivery(item.position, item.did, contextlib.nullcontext(item.events), item.size))
                self._client.resume(item.position)

        if cursor is None or isinstance(self._client, _Client):
            self._client.resume(cursor)
            run_client(self._client, on_message)
            return

        for message in self._client.replay(cursor):
            if self._is_stopped:
                return

            on_message(message)

    @te.override
    def save_cursor(self, cursor: int) -> None:
        run_flow(self._cursor.save_flow(cursor))

    @te.override
    def stop(self) -> None:
        self._is_stopped = True
        self._client.stop()


class _AsyncJetstreamConnection(AsyncConnection):
    def __init__(self, client: _AnyAsyncClient, cursor: Cursor) -> None:
        self._client = client
        self._cursor = cursor

    @te.override
    async def load_cursor(self) -> t.Optional[int]:
        return await run_flow_async(self._cursor.load_flow())

    @te.override
    async def receive(self, cursor: t.Optional[int], emit: t.Callable[[AsyncDelivery], t.Awaitable[None]]) -> None:
        async def on_message(message: SubscribeEventsMessage) -> None:
            item = _read(message, self._client)
            if item is not None:
                await emit(AsyncDelivery(item.position, item.did, to_async_changes(item.events), item.size))
                self._client.resume(item.position)

        if cursor is None or isinstance(self._client, _AsyncClient):
            self._client.resume(cursor)
            await run_client_async(self._client, on_message)
            return

        async for message in self._client.replay(cursor):
            await on_message(message)

    @te.override
    async def save_cursor(self, cursor: int) -> None:
        await run_flow_async(self._cursor.save_flow(cursor))

    @te.override
    async def stop(self) -> None:
        await self._client.stop()


def _to_position(start: t.Union[datetime, int, None], api_key: t.Optional[str]) -> t.Optional[int]:
    if start is None:
        return None
    if isinstance(start, datetime) != (api_key is None):
        raise ValueError('start must be a time, or the number of an event with api_key')
    if not isinstance(start, datetime):
        return start
    if start.tzinfo is None:
        raise ValueError('start must have a time zone')

    return _to_microseconds(start)


class JetstreamSource:
    """Events of Jetstream v2. Nothing is verified: the server is trusted.

    The server sends only the collections that have handlers, and the events of accounts. After a restart, and
    sometimes after a lost connection, the last 10 seconds come again. Events that the server does not keep any more,
    which are those of more than 36 hours ago on the public servers, are lost with a warning in the log.

    Example:
        >>> JetstreamSource(SQLiteSyncState('cursor.db'))

    Args:
        state: Storage of the cursor. Without one, every start begins with the live stream or at ``start``.
        dids: Accounts to follow. All by default.
        base_uri: Base websocket URI of the server.
        start: Where to start if there is no stored cursor: a time, or the number of an event to start after, which
            needs ``api_key``. 0 means everything in the archive. The live stream by default, also after a connection
            that was lost before its first event.
        api_key: Credential of the archive, which counts the downloaded bytes. With it, old events are read from the
            archive. Its cursor is the number of an event, which is valid for one server and its archive only.

    Raises:
        :class:`TypeError`: ``dids`` is a string.
        :class:`ValueError`: ``dids`` is empty, or ``start`` does not fit the use of the archive or has no time zone.
    """

    def __init__(
        self,
        state: t.Optional[AnyCursorStore] = None,
        *,
        dids: t.Optional[t.Collection[str]] = None,
        base_uri: str = DEFAULT_JETSTREAM,
        start: t.Union[datetime, int, None] = None,
        api_key: t.Optional[str] = None,
    ) -> None:
        if isinstance(dids, str):
            raise TypeError('dids must be a collection of DIDs')
        if dids is not None and not dids:
            raise ValueError('dids is empty, which would mean all accounts')

        self._state = state
        self._dids = dids
        self._base_uri = base_uri
        self._api_key = api_key
        self._cursor = Cursor(
            state, f'{"jetstream" if api_key is None else "archive"}:{base_uri}', _to_position(start, api_key)
        )

    def connect(self, collections: t.Collection[str]) -> Connection:
        """Get a connection for :class:`Indexer`."""
        check_sync_store(self._state)
        client_type = _Client if self._api_key is None else _ArchiveClient
        client = client_type(self._get_params(collections), self._base_uri, api_key=self._api_key)
        return _JetstreamConnection(client, self._cursor)

    def connect_async(self, collections: t.Collection[str]) -> AsyncConnection:
        """Get a connection for :class:`AsyncIndexer`."""
        client_type = _AsyncClient if self._api_key is None else _AsyncArchiveClient
        client = client_type(self._get_params(collections), self._base_uri, api_key=self._api_key)
        return _AsyncJetstreamConnection(client, self._cursor)

    def _get_params(self, collections: t.Collection[str]) -> _Params:
        params = _Params()
        if self._dids is not None:
            params['dids'] = sorted(self._dids)
        if not collections:
            params['kinds'] = ['identity', 'account']
        elif len(collections) <= _MAX_COLLECTIONS:
            params['collections'] = sorted(collections)

        return params
