"""Tornado adapter."""

import asyncio
import functools
import re
import sys
import typing as t
from urllib.parse import unquote

import typing_extensions as te
from atproto_core._timeouts import wait_for

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    HEARTBEAT_INTERVAL,
    MAX_MESSAGE_SIZE,
    STATUS_CLIENT_CLOSED_REQUEST,
    AsyncHttpRoutes,
    already_mounted,
    authenticate_route_async,
    check_async_handler,
    get_nsid,
    get_raw_request,
    missing_framework,
    read_nothing,
    refuse_route,
)
from atproto_server.http import AsyncReadChunk, XrpcRequest, XrpcResponse, close_body_async
from atproto_server.subscriptions import Frame, SubscriptionSocket

try:
    from tornado.httputil import HTTPServerRequest
    from tornado.routing import PathMatches, Rule
    from tornado.web import Application, RequestHandler, stream_request_body
    from tornado.websocket import WebSocketHandler
except ImportError as e:
    raise missing_framework('tornado') from e

if t.TYPE_CHECKING:
    from tornado.http1connection import HTTP1Connection

    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow
    from atproto_server.context import Context

_CredentialsT = t.TypeVar('_CredentialsT')
_HandlerT = t.TypeVar('_HandlerT', bound=RequestHandler)
_ArgumentsT = te.ParamSpec('_ArgumentsT')

_Respond = t.Callable[[XrpcRequest], t.Awaitable[XrpcResponse]]

_HANDSHAKE_TIMEOUT: t.Final = 10.0
_PREFIXES_SETTING: t.Final = 'atproto_server_prefixes'


def mount_xrpc(app: Application, server: 'AsyncXrpcServer[t.Any]', *, root_path: str = '') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    Tornado has no lifespan. When the server has one, call ``await server.startup()`` before the application listens
    and ``await server.shutdown()`` when it stops.

    Args:
        app: Application. Its own handlers of the same paths no longer get requests.
        server: Server with everything registered.
        root_path: Prefix of all paths, such as ``/api``.

    Raises:
        :class:`RuntimeError`: The application already has a server under the same prefix.
    """
    root_path = root_path.rstrip('/')
    prefix = f'{root_path}/xrpc'
    prefixes = app.settings.setdefault(_PREFIXES_SETTING, set())
    if prefix in prefixes:
        raise already_mounted()

    prefixes.add(prefix)
    methods = f'{re.escape(prefix)}/.*'

    rules = [
        Rule(_HandshakeMatches(methods), _SubscriptionHandler, {'server': server, 'prefix': prefix}),
        Rule(PathMatches(methods), _HttpHandler, {'respond': server.handle, 'prefix': prefix}),
    ]
    app.add_handlers('.*', rules)
    _add_http_routes(app, server, root_path)


def mount_oauth(app: Application, login: 'AsyncOAuthWebFlow', *, root_path: str = '') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application. Its own handlers of the same paths no longer get requests.
        login: Login with everything configured.
        root_path: Prefix of all paths, such as ``/api``.
    """
    _add_http_routes(app, login, root_path.rstrip('/'))


def _add_http_routes(app: Application, source: AsyncHttpRoutes, root_path: str) -> None:
    rules = [
        Rule(
            PathMatches(re.escape(root_path + path)),
            _HttpHandler,
            {'respond': functools.partial(source.handle_http_route, path)},
        )
        for path in source.http_routes
    ]
    app.add_handlers('.*', rules)


def require_auth(
    auth: AnyAuth[_CredentialsT], *, lxm: str = ''
) -> t.Callable[
    [t.Callable[te.Concatenate[_HandlerT, _CredentialsT, _ArgumentsT], t.Awaitable[None]]],
    t.Callable[te.Concatenate[_HandlerT, _ArgumentsT], t.Awaitable[None]],
]:
    """Decorate a method of an ordinary handler that gets the credentials of the caller before its path arguments.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(
        method: t.Callable[te.Concatenate[_HandlerT, _CredentialsT, _ArgumentsT], t.Awaitable[None]],
    ) -> t.Callable[te.Concatenate[_HandlerT, _ArgumentsT], t.Awaitable[None]]:
        check_async_handler(method)

        @functools.wraps(method)
        async def authenticated(handler: _HandlerT, /, *args: _ArgumentsT.args, **kwargs: _ArgumentsT.kwargs) -> None:
            try:
                request = build_request(handler.request, '', read_nothing)
                credentials = await authenticate_route_async(auth, request, lxm)
            except XrpcServerError as e:
                await send_response(refuse_route(e), handler)
                return

            await method(handler, credentials, *args, **kwargs)

        return authenticated

    return decorator


def get_request(ctx: 'Context[t.Any]') -> HTTPServerRequest:
    """Get the request of Tornado that a method serves.

    Raises:
        :class:`TypeError`: Another framework serves the method.
    """
    return get_raw_request(ctx, HTTPServerRequest)


def build_request(request: HTTPServerRequest, nsid: str, read_chunk: AsyncReadChunk) -> XrpcRequest:
    """Create the neutral request from a request of Tornado."""
    headers = request.headers
    if 'X-Consumed-Content-Encoding' in headers:
        # Tornado decompresses the body, so the length is wrong
        headers = headers.copy()
        headers.pop('Content-Length', None)

    return XrpcRequest(
        method=request.method or '',
        nsid=nsid,
        headers=headers.get_all(),
        read_chunk=read_chunk,
        query=request.query,
        url=request.full_url(),
        client=request.remote_ip,
        raw=request,
    )


def _set_head(response: XrpcResponse, handler: RequestHandler) -> None:
    handler.set_status(response.status)
    handler.clear_header('Content-Type')
    for name, value in response.headers.multi_items():
        handler.add_header(name, value)


async def send_response(response: XrpcResponse, handler: RequestHandler) -> None:
    """Send a response through a handler and finish it."""
    try:
        _set_head(response, handler)
    except Exception:
        await close_body_async(response.body)
        raise

    if isinstance(response.body, bytes):
        if handler.request.method == 'HEAD':
            # finish() would add the length of an empty body
            await handler.flush()

        handler.finish(response.body or None)
        return

    stream = response.aiter_body()
    try:
        async for chunk in stream:
            handler.write(chunk)
            await handler.flush()
    except Exception:  # noqa: BLE001
        # finishing would make a broken body look complete
        t.cast('HTTP1Connection', handler.request.connection).close()
        return
    finally:
        await stream.close()

    handler.finish()


class _HandshakeMatches(PathMatches):
    @te.override
    def match(self, request: HTTPServerRequest) -> t.Optional[t.Dict[str, t.Any]]:
        is_handshake = request.method == 'GET' and request.headers.get('Upgrade', '').lower() == 'websocket'
        return super().match(request) if is_handshake else None


@stream_request_body
class _HttpHandler(RequestHandler):
    """Leaves to the server what Tornado checks by itself: origins, XSRF cookies and caching."""

    def __init__(
        self, app: Application, request: HTTPServerRequest, *, respond: _Respond, prefix: t.Optional[str] = None
    ) -> None:
        super().__init__(app, request)
        self._respond = respond
        nsid = None if prefix is None else get_nsid(unquote(request.path), prefix)
        self._xrpc_request = build_request(request, nsid or '', self._read_chunk)

        self._chunks: asyncio.Queue[bytes] = asyncio.Queue(maxsize=1)
        self._is_body_wanted = asyncio.Event()
        self._is_body_received = False
        self._exchange: t.Optional[asyncio.Task[None]] = None

    @te.override
    async def prepare(self) -> None:
        """Let the server refuse a request before its body arrives."""
        if not _has_body(self.request):
            return

        # the server has its own limit for every method
        t.cast('HTTP1Connection', self.request.connection).set_max_body_size(sys.maxsize)
        self._exchange = asyncio.ensure_future(self._answer())
        await _wait_for_any(self._exchange, self._is_body_wanted.wait())

    @te.override
    async def data_received(self, chunk: bytes) -> None:
        assert self._exchange is not None
        await _wait_for_any(self._exchange, self._chunks.put(chunk))

    async def _serve(self) -> None:
        self._is_body_received = True
        if self._exchange is None:
            self._exchange = asyncio.ensure_future(self._answer())

        await _wait_for_any(self._exchange, self._chunks.put(b''))
        await asyncio.wait({self._exchange})
        if self._xrpc_request.cancelled:
            self.set_status(STATUS_CLIENT_CLOSED_REQUEST)
            return

        self._exchange.result()

    get = head = post = put = patch = delete = options = _serve

    @te.override
    def check_xsrf_cookie(self) -> None:
        pass

    @te.override
    def check_trusted_origin(self, origin: str) -> bool:
        return True

    @te.override
    def compute_etag(self) -> None:
        return None

    @te.override
    def on_connection_close(self) -> None:
        super().on_connection_close()
        if self._exchange is not None and not self._exchange.done():
            self._xrpc_request.cancelled = True
            self._exchange.cancel()

    async def _read_chunk(self) -> bytes:
        self._is_body_wanted.set()
        return await self._chunks.get()

    async def _answer(self) -> None:
        response = await self._respond(self._xrpc_request)
        if not self._is_body_received:
            self.set_header('Connection', 'close')

        await send_response(response, self)


def _has_body(request: HTTPServerRequest) -> bool:
    return 'Transfer-Encoding' in request.headers or request.headers.get('Content-Length', '0') != '0'


async def _wait_for_any(exchange: 'asyncio.Task[None]', step: t.Coroutine[t.Any, t.Any, t.Any]) -> None:
    """Wait for a step of the exchange, or for its end when the step is not needed anymore."""
    task = asyncio.ensure_future(step)
    try:
        await asyncio.wait({exchange, task}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        task.cancel()


class _Socket(SubscriptionSocket):
    """Lets the server decide about a handshake that Tornado drives."""

    def __init__(self, handler: '_SubscriptionHandler') -> None:
        self._handler = handler
        self._messages: asyncio.Queue[t.Optional[Frame]] = asyncio.Queue()
        self.subprotocol: t.Optional[str] = None
        self.is_decided = asyncio.Event()
        self.is_open = asyncio.Event()

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        self.subprotocol = subprotocol
        self.is_decided.set()
        await wait_for(self.is_open.wait(), _HANDSHAKE_TIMEOUT)

    async def reject(self, response: XrpcResponse) -> None:
        await send_response(response, self._handler)

    async def send(self, frame: Frame) -> None:
        await self._handler.write_message(frame, binary=isinstance(frame, bytes))

    async def receive(self) -> t.Optional[Frame]:
        return await self._messages.get()

    async def close(self, code: int, reason: str) -> None:
        self._handler.close(code, reason)

    def add_message(self, message: t.Optional[Frame]) -> None:
        self._messages.put_nowait(message)


class _SubscriptionHandler(WebSocketHandler):
    def __init__(
        self, app: Application, request: HTTPServerRequest, *, server: 'AsyncXrpcServer[t.Any]', prefix: str
    ) -> None:
        super().__init__(app, request)
        self._server = server
        self._nsid = get_nsid(unquote(request.path), prefix) or ''
        self._socket = _Socket(self)
        self._call: t.Optional[asyncio.Task[None]] = None

    @te.override
    async def get(self, *args: str, **kwargs: str) -> None:
        request = build_request(self.request, self._nsid, read_nothing)
        self._call = asyncio.ensure_future(self._server.connect(request, self._socket))
        try:
            await _wait_for_any(self._call, self._socket.is_decided.wait())
            if not self._call.done():
                await super().get()
            elif not self._call.cancelled():
                self._call.result()
        finally:
            request.cancelled = True
            self._call.cancel()

    @property
    @te.override
    def max_message_size(self) -> int:
        return MAX_MESSAGE_SIZE

    @property
    @te.override
    def ping_interval(self) -> float:
        return HEARTBEAT_INTERVAL

    @te.override
    def check_origin(self, origin: str) -> bool:
        return True

    @te.override
    def select_subprotocol(self, subprotocols: t.List[str]) -> t.Optional[str]:
        return self._socket.subprotocol

    def _finish_handshake(self) -> None:
        self._socket.is_open.set()

    open = _finish_handshake

    @te.override
    def on_message(self, message: Frame) -> None:
        if self._call is not None and not self._call.done():
            self._socket.add_message(message)

    @te.override
    def on_close(self) -> None:
        self._socket.add_message(None)
        if self._call is not None and not self._socket.is_open.is_set():
            self._call.cancel()
