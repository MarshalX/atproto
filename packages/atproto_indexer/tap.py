import base64
import contextlib
import threading
import typing as t
from urllib.parse import urlsplit

import httpx
import typing_extensions as te
from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core.cid import CID
from atproto_repo.sync.events import AccountEvent, IdentityEvent, RecordEvent
from atproto_subscription.websocket import AsyncWebsocketClient, WebsocketClient, WebsocketClientBase
from pydantic_core import from_json, to_json
from websockets.exceptions import ConnectionClosed, InvalidStatus

from atproto_indexer._connection import (
    AsyncConnection,
    AsyncDelivery,
    Connection,
    Events,
    ReconnectingMixin,
    SyncDelivery,
    logger,
    run_client,
    run_client_async,
    to_async_changes,
)
from atproto_indexer._data import decode_json_value
from atproto_indexer.exceptions import TapError

DEFAULT_TAP: t.Final = 'http://localhost:2480'

_MAX_MESSAGE_SIZE: t.Final = 32 * 1024 * 1024
_WEBSOCKET_SCHEMES: t.Final = {'http': 'ws', 'https': 'wss', 'ws': 'ws', 'wss': 'wss'}
_HTTP_SCHEMES: t.Final = {'ws': 'http', 'wss': 'https'}
_HTTP_TIMEOUT: t.Final = 60.0
_MAX_REPOS_PER_REQUEST: t.Final = 1000
_ACTIONS: t.Final = frozenset({'create', 'update', 'delete'})
_REFUSALS: t.Final = frozenset({401, 403, 404})


_HttpClientT = t.TypeVar('_HttpClientT', httpx.Client, httpx.AsyncClient)


class _Message(t.NamedTuple):
    position: int
    did: str
    events: Events
    size: int


def _to_record_event(data: t.Dict[str, t.Any]) -> RecordEvent:
    action = data['action']
    if action not in _ACTIONS:
        raise ValueError('unknown action')

    record = data.get('record')
    is_delete: bool = action == 'delete'
    cid = data.get('cid')
    return RecordEvent(
        did=data['did'],
        rev=data['rev'],
        action=action,
        collection=data['collection'],
        rkey=data['rkey'],
        cid=CID(cid) if cid and not is_delete else None,
        record=decode_json_value(record) if isinstance(record, dict) and not is_delete else None,
        live=bool(data.get('live')),
    )


def _to_account_events(data: t.Dict[str, t.Any]) -> Events:
    is_active = bool(data['is_active'])
    status = None if is_active else data.get('status')
    return [IdentityEvent(data['did'], data.get('handle')), AccountEvent(data['did'], is_active, status)]


def _read(raw_frame: t.Union[str, bytes]) -> _Message:
    data = from_json(raw_frame)
    if data['type'] == 'record':
        record = _to_record_event(data['record'])
        return _Message(int(data['id']), record.did, [record], len(raw_frame))
    if data['type'] == 'identity':
        events = _to_account_events(data['identity'])
        return _Message(int(data['id']), events[0].did, events, len(raw_frame))

    raise ValueError('unknown type')


class _TapMixin(ReconnectingMixin, WebsocketClientBase[_Message]):
    """Framing of Tap."""

    _error_class = TapError

    def __init__(self, base_uri: str, password: t.Optional[str]) -> None:
        super().__init__('channel', base_uri, max_message_size_bytes=_MAX_MESSAGE_SIZE)
        self._password = password

    @te.override
    def _get_connect_kwargs(self) -> t.Dict[str, t.Any]:
        kwargs = super()._get_connect_kwargs()
        if self._password is not None:
            credentials = base64.b64encode(f'admin:{self._password}'.encode()).decode()
            kwargs['additional_headers'] = {'Authorization': f'Basic {credentials}'}

        return kwargs

    @te.override
    def _decode_frame(self, raw_frame: t.Union[str, bytes]) -> t.Optional[_Message]:
        try:
            return _read(raw_frame)
        except (ValueError, KeyError, TypeError) as e:
            # it stays unconfirmed, so Tap sends it again
            logger.warning('Passed over a malformed event of Tap: %r', e)
            return None

    @te.override
    def _handle_websocket_error_or_stop(self, exception: Exception) -> bool:
        if isinstance(exception, InvalidStatus) and exception.response.status_code in _REFUSALS:
            raise TapError(f'Tap answers with status {exception.response.status_code}') from exception

        return super()._handle_websocket_error_or_stop(exception)


def _to_ack(position: int) -> str:
    return to_json({'type': 'ack', 'id': position}).decode()


class _Client(_TapMixin, WebsocketClient[_Message]):
    def acknowledge(self, position: int) -> bool:
        """Tell Tap that an event is handled.

        Returns:
            Whether it was sent.
        """
        client = self._client
        if client is None:
            return False

        with contextlib.suppress(ConnectionClosed, OSError):
            client.send(_to_ack(position))
            return True

        return False


class _AsyncClient(_TapMixin, AsyncWebsocketClient[_Message]):
    async def acknowledge(self, position: int) -> bool:
        """Tell Tap that an event is handled. See :meth:`_Client.acknowledge`."""
        client = self._client
        if client is None:
            return False

        with contextlib.suppress(ConnectionClosed, OSError):
            await client.send(_to_ack(position))
            return True

        return False


class _Inbox:
    """Events that Tap may send again: those at hand, and those whose acknowledgement could not be sent."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: t.Set[int] = set()
        self._unsent: t.Set[int] = set()

    def add(self, position: int) -> bool:
        """Tell whether an event is new."""
        with self._lock:
            if position in self._pending or position in self._unsent:
                return False

            self._pending.add(position)
            return True

    def finish(self, position: int, is_sent: bool) -> None:
        with self._lock:
            self._pending.discard(position)
            if not is_sent:
                self._unsent.add(position)

    def take_unsent(self) -> t.List[int]:
        with self._lock:
            return list(self._unsent)

    def mark_sent(self, position: int) -> None:
        with self._lock:
            self._unsent.discard(position)


class _TapConnection(Connection):
    def __init__(self, base_uri: str, password: t.Optional[str]) -> None:
        self._client = _Client(base_uri, password)
        self._inbox = _Inbox()

    @te.override
    def receive(self, cursor: t.Optional[int], emit: t.Callable[[SyncDelivery], None]) -> None:
        def on_message(message: _Message) -> None:
            is_new = self._inbox.add(message.position)
            for position in self._inbox.take_unsent():
                if self._client.acknowledge(position):
                    self._inbox.mark_sent(position)

            if is_new:
                emit(SyncDelivery(message.position, message.did, contextlib.nullcontext(message.events), message.size))

        run_client(self._client, on_message)

    @te.override
    def confirm(self, delivery: SyncDelivery) -> None:
        self._inbox.finish(delivery.position, self._client.acknowledge(delivery.position))

    @te.override
    def stop(self) -> None:
        self._client.stop()


class _AsyncTapConnection(AsyncConnection):
    def __init__(self, base_uri: str, password: t.Optional[str]) -> None:
        self._client = _AsyncClient(base_uri, password)
        self._inbox = _Inbox()

    @te.override
    async def receive(self, cursor: t.Optional[int], emit: t.Callable[[AsyncDelivery], t.Awaitable[None]]) -> None:
        async def on_message(message: _Message) -> None:
            is_new = self._inbox.add(message.position)
            for position in self._inbox.take_unsent():
                if await self._client.acknowledge(position):
                    self._inbox.mark_sent(position)

            if is_new:
                await emit(AsyncDelivery(message.position, message.did, to_async_changes(message.events), message.size))

        await run_client_async(self._client, on_message)

    @te.override
    async def confirm(self, delivery: AsyncDelivery) -> None:
        self._inbox.finish(delivery.position, await self._client.acknowledge(delivery.position))

    @te.override
    async def stop(self) -> None:
        await self._client.stop()


def _manage_flow(
    client: t.Union[httpx.Client, httpx.AsyncClient], action: t.Literal['add', 'remove'], dids: t.Iterable[str]
) -> Flow[None]:
    if isinstance(dids, str):
        raise TypeError('dids must be an iterable of DIDs')

    remaining = list(dids)
    for did in remaining:
        if not did.startswith('did:'):
            raise ValueError(f'{did!r} is not a DID')

    for start in range(0, len(remaining), _MAX_REPOS_PER_REQUEST):
        body = {'dids': remaining[start : start + _MAX_REPOS_PER_REQUEST]}
        try:
            response: httpx.Response = yield call(client.post, f'/repos/{action}', json=body)
        except httpx.HTTPError as e:
            raise TapError(f'Could not reach Tap: {e!r}') from e

        if response.status_code != httpx.codes.OK:
            raise TapError(f'Tap answers with status {response.status_code}')


class TapSource:
    """Events of a Tap instance, which verifies them, keeps the state and fetches repositories.

    Each event is acknowledged after its handlers. Accounts are chosen with :meth:`add_repos` or in the settings of
    Tap, and collections in its settings. One indexer at a time may be connected.

    Example:
        >>> source = TapSource('http://localhost:2480', password='...')
        >>> source.add_repos(['did:plc:kvwvcn5iqfooopmyzvb4qzba'])

    Args:
        url: URL of the instance.
        password: Password of the administrator, if the instance has one.

    Raises:
        :class:`ValueError`: The URL is malformed.
    """

    def __init__(self, url: str = DEFAULT_TAP, *, password: t.Optional[str] = None) -> None:
        parts = urlsplit(url)
        scheme = _WEBSOCKET_SCHEMES.get(parts.scheme)
        if scheme is None or not parts.hostname:
            raise ValueError('url must be an HTTP or WebSocket URL')

        parts = parts._replace(path=parts.path.rstrip('/'))
        self._base_uri = parts._replace(scheme=scheme).geturl()
        self._http_uri = parts._replace(scheme=_HTTP_SCHEMES[scheme]).geturl()
        self._password = password

    def add_repos(self, dids: t.Iterable[str]) -> None:
        """Let Tap follow accounts. It fetches their repositories first. Those that it follows already stay as they are.

        Args:
            dids: DIDs of the accounts.

        Raises:
            :class:`TypeError`: ``dids`` is a string.
            :class:`ValueError`: One of them is not a DID. None is added then.
            :class:`TapError`: Tap can not be reached or refuses.
        """
        with self._make_http_client(httpx.Client) as client:
            run_flow(_manage_flow(client, 'add', dids))

    async def add_repos_async(self, dids: t.Iterable[str]) -> None:
        """Let Tap follow accounts. See :meth:`add_repos`."""
        async with self._make_http_client(httpx.AsyncClient) as client:
            await run_flow_async(_manage_flow(client, 'add', dids))

    def remove_repos(self, dids: t.Iterable[str]) -> None:
        """Let Tap forget accounts. Handlers are not told about their records. See :meth:`add_repos`."""
        with self._make_http_client(httpx.Client) as client:
            run_flow(_manage_flow(client, 'remove', dids))

    async def remove_repos_async(self, dids: t.Iterable[str]) -> None:
        """Let Tap forget accounts. See :meth:`remove_repos`."""
        async with self._make_http_client(httpx.AsyncClient) as client:
            await run_flow_async(_manage_flow(client, 'remove', dids))

    def _make_http_client(self, client_type: t.Type[_HttpClientT]) -> _HttpClientT:
        auth = None if self._password is None else ('admin', self._password)
        return client_type(base_url=self._http_uri, auth=auth, timeout=_HTTP_TIMEOUT)

    def connect(self, collections: t.Collection[str]) -> Connection:
        """Get a connection for :class:`Indexer`."""
        return _TapConnection(self._base_uri, self._password)

    def connect_async(self, collections: t.Collection[str]) -> AsyncConnection:
        """Get a connection for :class:`AsyncIndexer`."""
        return _AsyncTapConnection(self._base_uri, self._password)
