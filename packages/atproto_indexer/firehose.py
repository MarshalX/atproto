import typing as t

import typing_extensions as te
from atproto_client.exceptions import ModelError
from atproto_client.models.common import XrpcError
from atproto_core._effects import run_flow, run_flow_async
from atproto_firehose import (
    AsyncFirehoseSubscribeReposClient,
    FirehoseSubscribeReposClient,
    parse_subscribe_repos_message,
)
from atproto_firehose.exceptions import FirehoseError
from atproto_repo.sync import AsyncRepoTracker, AsyncSyncStateStore, RepoTracker, SyncStateStore
from atproto_repo.sync._messages import SubscribeReposEvent
from atproto_subscription.frames import MessageFrame

from atproto_indexer._connection import (
    AsyncConnection,
    AsyncDelivery,
    Connection,
    Cursor,
    Events,
    Fail,
    ReconnectingMixin,
    SyncDelivery,
    check_sync_store,
    logger,
    run_client,
    run_client_async,
)
from atproto_indexer._fetches import AsyncFetches, Fetches

DEFAULT_RELAY: t.Final = 'wss://bsky.network/xrpc'
DEFAULT_MAX_FETCHES: t.Final = 4

_CONSUMER_TOO_SLOW: t.Final = 'ConsumerTooSlow'


class _FirehoseMixin(ReconnectingMixin):
    @te.override
    def _handle_websocket_error_or_stop(self, exception: Exception) -> bool:
        reason = exception.args[0] if isinstance(exception, FirehoseError) and exception.args else None
        if isinstance(reason, XrpcError) and reason.error == _CONSUMER_TOO_SLOW:
            logger.warning('%s closed the connection because events are handled too slowly', self._base_uri)
            return False

        return super()._handle_websocket_error_or_stop(exception)


class _Client(_FirehoseMixin, FirehoseSubscribeReposClient):
    pass


class _AsyncClient(_FirehoseMixin, AsyncFirehoseSubscribeReposClient):
    pass


class _Message(t.NamedTuple):
    position: int
    did: t.Optional[str] = None
    event: t.Optional[SubscribeReposEvent] = None  #: None if there is nothing to track.

    @property
    def size(self) -> int:
        blocks: bytes = getattr(self.event, 'blocks', b'')
        return len(blocks)


def _read(frame: MessageFrame, dids: t.Optional[t.Container[str]]) -> t.Optional[_Message]:
    """Read a message, that of an account which is not followed only as far as the cursor needs."""
    position = frame.body.get('seq')
    if not isinstance(position, int):
        logger.warning('The relay says: %s %s', frame.body.get('name'), frame.body.get('message'))
        return None

    did = frame.body.get('repo' if frame.type == '#commit' else 'did')
    if not isinstance(did, str) or (dids is not None and did not in dids):
        return _Message(position)

    try:
        return _Message(position, did, parse_subscribe_repos_message(frame))
    except (ModelError, KeyError) as e:
        logger.warning('Passed over a malformed event of %s at %s: %r', did, position, e)
        return _Message(position)


class _FirehoseConnection(Connection):
    def __init__(self, source: 'VerifiedFirehose', tracker: RepoTracker, cursor: Cursor) -> None:
        self._dids = source.dids
        self._tracker = tracker
        self._cursor = cursor
        self._client = _Client(base_uri=source.base_uri)
        self._fetches = Fetches(tracker, source.max_fetches, source.dids)

    @te.override
    def load_cursor(self) -> t.Optional[int]:
        return run_flow(self._cursor.load_flow())

    @te.override
    def receive(self, cursor: t.Optional[int], emit: t.Callable[[SyncDelivery], None]) -> None:
        if cursor is not None:
            self._client.update_params({'cursor': cursor})

        def on_message(frame: MessageFrame) -> None:
            message = _read(frame, self._dids)
            if message is None:
                return

            changes = None if message.event is None else self._tracker.track(message.event)
            emit(SyncDelivery(message.position, message.did, changes, message.size))
            self._client.update_params({'cursor': message.position})

        run_client(self._client, on_message)

    @te.override
    def maintain(self, handle: t.Callable[[Events], None], fail: Fail) -> None:
        self._fetches.run(handle, fail)

    @te.override
    def save_cursor(self, cursor: int) -> None:
        run_flow(self._cursor.save_flow(cursor))

    @te.override
    def wind_down(self) -> None:
        self._fetches.stop()

    @te.override
    def stop(self) -> None:
        self._client.stop()

    @te.override
    def close(self) -> None:
        self._tracker.close()


class _AsyncFirehoseConnection(AsyncConnection):
    def __init__(self, source: 'VerifiedFirehose', tracker: AsyncRepoTracker, cursor: Cursor) -> None:
        self._dids = source.dids
        self._tracker = tracker
        self._cursor = cursor
        self._client = _AsyncClient(base_uri=source.base_uri)
        self._fetches = AsyncFetches(tracker, source.max_fetches, source.dids)

    @te.override
    async def load_cursor(self) -> t.Optional[int]:
        return await run_flow_async(self._cursor.load_flow())

    @te.override
    async def receive(self, cursor: t.Optional[int], emit: t.Callable[[AsyncDelivery], t.Awaitable[None]]) -> None:
        if cursor is not None:
            self._client.update_params({'cursor': cursor})

        async def on_message(frame: MessageFrame) -> None:
            message = _read(frame, self._dids)
            if message is None:
                return

            changes = None if message.event is None else self._tracker.track(message.event)
            await emit(AsyncDelivery(message.position, message.did, changes, message.size))
            self._client.update_params({'cursor': message.position})

        await run_client_async(self._client, on_message)

    @te.override
    async def maintain(self, handle: t.Callable[[Events], t.Awaitable[None]], fail: Fail) -> None:
        await self._fetches.run(handle, fail)

    @te.override
    async def save_cursor(self, cursor: int) -> None:
        await run_flow_async(self._cursor.save_flow(cursor))

    @te.override
    def wind_down(self) -> None:
        self._fetches.stop()

    @te.override
    async def stop(self) -> None:
        await self._client.stop()

    @te.override
    async def close(self) -> None:
        await self._tracker.close()


class VerifiedFirehose:
    """Events of a relay or a PDS, verified here. Repositories with a gap are fetched again from their hosts.

    Every event of the followed accounts is verified, whatever its collection, because each one builds on the
    previous. One CPU core verifies some hundreds of events in a second, so follow a part of the network with
    ``dids``, and use :class:`TapSource` or :class:`JetstreamSource` for all of it.

    Example:
        >>> VerifiedFirehose(SQLiteSyncState('sync.db'))
        >>> VerifiedFirehose(tracker=AsyncRepoTracker(SQLiteSyncState('sync.db'), on_unknown='backfill'))

    Args:
        state: Storage of the state of the repositories and of the cursor. In memory by default, which starts over
            after a restart.
        tracker: Tracker with other settings, in place of ``state``. The kind of the indexer decides which one it needs.
            Running the indexer ends with closing it.
        dids: Accounts to follow. All by default. The container may change while the indexer runs. If it can be iterated
            and the tracker has ``on_unknown='backfill'``, new accounts are fetched at once, else at their next event.
        base_uri: Base websocket URI of the server.
        start: Sequence number to start after if there is no stored cursor. 0 means everything that the server keeps.
            The live stream by default.
        max_fetches: Number of repositories to fetch at a time.

    Raises:
        :class:`ValueError`: Both ``state`` and ``tracker`` are given.
        :class:`TypeError`: ``dids`` is a string.
    """

    def __init__(
        self,
        state: t.Optional[t.Union[SyncStateStore, AsyncSyncStateStore]] = None,
        *,
        tracker: t.Optional[t.Union[RepoTracker, AsyncRepoTracker]] = None,
        dids: t.Optional[t.Container[str]] = None,
        base_uri: str = DEFAULT_RELAY,
        start: t.Optional[int] = None,
        max_fetches: int = DEFAULT_MAX_FETCHES,
    ) -> None:
        if state is not None and tracker is not None:
            raise ValueError('Pass the state to the tracker')
        if isinstance(dids, str):
            raise TypeError('dids must be a container of DIDs')

        self._state = state
        self._tracker = tracker
        self._start = start
        self.dids = dids
        self.base_uri = base_uri
        self.max_fetches = max_fetches

    def connect(self, collections: t.Collection[str]) -> Connection:
        """Get a connection for :class:`Indexer`."""
        if isinstance(self._tracker, AsyncRepoTracker):
            raise TypeError('Indexer needs a RepoTracker')

        check_sync_store(self._state)
        tracker = self._tracker or RepoTracker(t.cast('t.Optional[SyncStateStore]', self._state))
        return _FirehoseConnection(self, tracker, self._get_cursor(tracker))

    def connect_async(self, collections: t.Collection[str]) -> AsyncConnection:
        """Get a connection for :class:`AsyncIndexer`."""
        if isinstance(self._tracker, RepoTracker):
            raise TypeError('AsyncIndexer needs an AsyncRepoTracker')

        tracker = self._tracker or AsyncRepoTracker(self._state)
        return _AsyncFirehoseConnection(self, tracker, self._get_cursor(tracker))

    def _get_cursor(self, tracker: t.Union[RepoTracker, AsyncRepoTracker]) -> Cursor:
        return Cursor(tracker.state, f'firehose:{self.base_uri}', self._start)
