import contextlib
import logging
import typing as t

import typing_extensions as te
from atproto_core._effects import Call, Flow
from atproto_repo.sync.events import RepoEvent
from atproto_subscription.websocket import AsyncWebsocketClient, WebsocketClient, WebsocketClientBase
from websockets.exceptions import ConnectionClosedOK, InvalidStatus

from atproto_indexer._callables import is_async_callable
from atproto_indexer._schedule import Delivery

T = t.TypeVar('T')

logger = logging.getLogger('atproto_indexer')

_PING_TIMEOUT: t.Final = 300.0
_TOO_MANY_REQUESTS: t.Final = 429

Events = t.Sequence[RepoEvent]
SyncChanges = t.ContextManager[Events]
AsyncChanges = t.AsyncContextManager[Events]
SyncDelivery = Delivery[SyncChanges]
AsyncDelivery = Delivery[AsyncChanges]


Fail = t.Callable[[BaseException], None]


class StopSignal(t.NamedTuple):
    is_set: t.Callable[[], bool]
    wait: t.Callable[[float], object]  #: Waits for a number of seconds and tells whether the indexer stops.


class StoppedError(Exception):
    """The indexer stops, so the events at hand are left for the next start."""


class Connection:
    """Running source, used from threads."""

    def load_cursor(self) -> t.Optional[int]:
        """Get the stored position. None if there is none or the source keeps it."""
        return None

    def receive(self, cursor: t.Optional[int], emit: t.Callable[[SyncDelivery], None]) -> None:
        """Pass on deliveries until :meth:`stop` is called."""
        raise NotImplementedError

    def maintain(self, handle: t.Callable[[Events], None], fail: Fail) -> None:
        """Do background work, if there is any, until :meth:`wind_down` is called. ``fail`` stops the indexer."""

    def confirm(self, delivery: SyncDelivery) -> None:
        """Note that a delivery is handled."""

    def save_cursor(self, cursor: int) -> None:
        """Store the position up to which every delivery is handled."""

    def wind_down(self) -> None:
        """Start no more background work, while running handlers may still be confirmed."""

    def stop(self) -> None:
        """Make :meth:`receive` return."""
        raise NotImplementedError

    def close(self) -> None:
        """Free resources when nothing runs any more."""


class AsyncConnection:
    """Asynchronous counterpart of :class:`Connection`."""

    async def load_cursor(self) -> t.Optional[int]:
        return None

    async def receive(self, cursor: t.Optional[int], emit: t.Callable[[AsyncDelivery], t.Awaitable[None]]) -> None:
        raise NotImplementedError

    async def maintain(self, handle: t.Callable[[Events], t.Awaitable[None]], fail: Fail) -> None:
        pass

    async def confirm(self, delivery: AsyncDelivery) -> None:
        pass

    async def save_cursor(self, cursor: int) -> None:
        pass

    def wind_down(self) -> None:
        pass

    async def stop(self) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        pass


class Source(te.Protocol):
    """Where events come from."""

    def connect(self, collections: t.Collection[str]) -> Connection:
        """Get a connection that gives at least the events of the collections, and all that are not of records."""
        ...

    def connect_async(self, collections: t.Collection[str]) -> AsyncConnection:
        """Asynchronous counterpart of :meth:`connect`. It is called in the event loop."""
        ...


@contextlib.asynccontextmanager
async def to_async_changes(events: Events) -> t.AsyncGenerator[Events, None]:
    yield events


class ReconnectingMixin(WebsocketClientBase[t.Any]):
    """Also reconnects when the server closes the connection normally, and logs why."""

    @te.override
    def _get_connect_kwargs(self) -> t.Dict[str, t.Any]:
        # the answer to a ping comes after the events that slow handlers let wait
        return {**super()._get_connect_kwargs(), 'ping_timeout': _PING_TIMEOUT}

    @te.override
    def _handle_websocket_error_or_stop(self, exception: Exception) -> bool:
        if isinstance(exception, ConnectionClosedOK):
            logger.info('Connection to %s was closed', self._base_uri)
            return False

        is_throttled = isinstance(exception, InvalidStatus) and exception.response.status_code == _TOO_MANY_REQUESTS
        should_stop = not is_throttled and super()._handle_websocket_error_or_stop(exception)
        logger.warning('Connection to %s is lost: %r', self._base_uri, exception)
        return should_stop


class CursorStore(te.Protocol):
    """Storage of cursors. The stores of :mod:`atproto_repo.sync` are such storages."""

    def get_cursor(self, source: str) -> t.Optional[int]: ...

    def set_cursor(self, source: str, cursor: int) -> None: ...


class AsyncCursorStore(te.Protocol):
    """Asynchronous counterpart of :class:`CursorStore`."""

    async def get_cursor(self, source: str) -> t.Optional[int]: ...

    async def set_cursor(self, source: str, cursor: int) -> None: ...


AnyCursorStore = t.Union[CursorStore, AsyncCursorStore]


class Cursor:
    """Stored position in one stream. The name has the server, because positions of another one mean nothing."""

    def __init__(self, store: t.Optional[AnyCursorStore], name: str, start: t.Optional[int]) -> None:
        self._store = store
        self._name = name
        self._start = start

    def load_flow(self) -> Flow[t.Optional[int]]:
        """Get the position to continue after. None for the live stream."""
        if self._store is None:
            return self._start

        function = self._store.get_cursor
        cursor: t.Optional[int] = yield Call(function, (self._name,), blocking=not is_async_callable(function))
        return self._start if cursor is None else cursor

    def save_flow(self, cursor: int) -> Flow[None]:
        if self._store is not None:
            function = self._store.set_cursor
            yield Call(function, (self._name, cursor), blocking=not is_async_callable(function))


def check_sync_store(store: t.Optional[AnyCursorStore]) -> None:
    if store is not None and is_async_callable(store.get_cursor):
        raise TypeError(f'{type(store).__name__} works with AsyncIndexer only')


def run_client(client: WebsocketClient[T], on_message: t.Callable[[T], None]) -> None:
    """Read messages until the client is stopped. A failure to take one is raised."""
    failures: t.List[BaseException] = []

    def on_error(error: BaseException) -> None:
        failures.append(error)
        client.stop()

    client.start(on_message, on_error)
    if failures:
        raise failures[0]


async def run_client_async(
    client: AsyncWebsocketClient[T], on_message: t.Callable[[T], t.Coroutine[t.Any, t.Any, None]]
) -> None:
    """Asynchronous counterpart of :func:`run_client`."""
    failures: t.List[BaseException] = []

    async def on_error(error: BaseException) -> None:
        failures.append(error)
        await client.stop()

    await client.start(on_message, on_error)
    if failures:
        raise failures[0]
