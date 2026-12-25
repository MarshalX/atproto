"""aiohttp adapter."""

import asyncio
import functools
import typing as t

import typing_extensions as te

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    HEARTBEAT_INTERVAL,
    MAX_MESSAGE_SIZE,
    STATUS_CLIENT_CLOSED_REQUEST,
    AsyncHttpRoutes,
    already_mounted,
    authenticate_route_async,
    body_already_read,
    check_async_handler,
    client_disconnected,
    get_raw_request,
    missing_framework,
    read_nothing,
    refuse_route,
)
from atproto_server.http import AsyncReadChunk, XrpcRequest, XrpcResponse
from atproto_server.subscriptions import Frame, SubscriptionSocket

try:
    from aiohttp import WSMsgType, web
    from multidict import CIMultiDict
except ImportError as e:
    raise missing_framework('aiohttp') from e

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow
    from atproto_server.context import Context

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_ViewT = t.TypeVar('_ViewT', bound=web.View)
_OwnerT = t.TypeVar('_OwnerT')
_ResponseT = t.TypeVar('_ResponseT', bound=web.StreamResponse)

_Respond = t.Callable[[XrpcRequest], t.Awaitable[XrpcResponse]]
_RouteHandler = t.Callable[[web.Request], t.Awaitable[web.StreamResponse]]

_DISCONNECT_CHECK_INTERVAL: t.Final = 0.5
_XRPC_PATH: t.Final = '/xrpc/{nsid}'


def mount_xrpc(app: web.Application, server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    To serve them under a prefix, mount them into an application for ``app.add_subapp()``.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server.
        server: Server with everything registered.

    Raises:
        :class:`RuntimeError`: The application already has a server.
    """
    if any(resource.canonical == _XRPC_PATH for resource in app.router.resources()):
        raise already_mounted()

    async def serve_method(request: web.Request) -> web.StreamResponse:
        nsid = request.match_info['nsid'].rstrip('/')
        if request.method == 'GET' and request.headers.get('upgrade', '').lower() == 'websocket':
            return await _serve_subscription(server, request, nsid)

        return await _serve_http(request, nsid, server.handle)

    app.router.add_route('*', '/xrpc/{nsid:(?s:.*)}', serve_method)
    _add_http_routes(app, server)
    app.cleanup_ctx.append(_create_lifespan(server))


def mount_oauth(app: web.Application, login: 'AsyncOAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application that is not started yet.
        login: Login with everything configured.
    """
    _add_http_routes(app, login)


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, handler: t.Callable[[_ViewT, _CredentialsT_co], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[[_ViewT], t.Coroutine[t.Any, t.Any, web.StreamResponse]]: ...

    @t.overload
    def __call__(
        self, handler: t.Callable[[web.Request, _CredentialsT_co], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[[web.Request], t.Coroutine[t.Any, t.Any, web.StreamResponse]]: ...

    @t.overload
    def __call__(
        self, handler: t.Callable[[_OwnerT, web.Request, _CredentialsT_co], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[[_OwnerT, web.Request], t.Coroutine[t.Any, t.Any, web.StreamResponse]]: ...


def require_auth(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Decorate a handler of an ordinary route that gets the credentials of the caller after the request.

    A method of a class gets the same after ``self``. A method of ``web.View`` gets only the credentials.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(handler: t.Callable[..., t.Any]) -> t.Any:
        check_async_handler(handler)

        @functools.wraps(handler)
        async def authenticated(*args: t.Any) -> web.StreamResponse:
            request = args[-1].request if isinstance(args[-1], web.View) else args[-1]
            try:
                credentials = await authenticate_route_async(auth, build_request(request, '', read_nothing), lxm)
            except XrpcServerError as e:
                return await send_response(refuse_route(e), request)

            return t.cast('web.StreamResponse', await handler(*args, credentials))

        return authenticated

    return decorator


def get_request(ctx: 'Context[t.Any]') -> web.Request:
    """Get the request of aiohttp that a method serves.

    Raises:
        :class:`TypeError`: Another framework serves the method.
    """
    return get_raw_request(ctx, web.Request)


def _add_http_routes(app: web.Application, source: AsyncHttpRoutes) -> None:
    for path in source.http_routes:
        app.router.add_route('*', path, _create_route_handler(functools.partial(source.handle_http_route, path)))


def _create_route_handler(respond: _Respond) -> _RouteHandler:
    async def serve_route(request: web.Request) -> web.StreamResponse:
        return await _serve_http(request, '', respond)

    return serve_route


def _create_lifespan(server: 'AsyncXrpcServer[t.Any]') -> t.Callable[[web.Application], t.AsyncIterator[None]]:
    async def run_lifespan(_: web.Application) -> t.AsyncIterator[None]:
        await server.startup()
        yield
        await server.shutdown()

    return run_lifespan


def build_request(request: web.Request, nsid: str, read_chunk: AsyncReadChunk) -> XrpcRequest:
    """Create the neutral request from a request of aiohttp."""
    return XrpcRequest(
        method=request.method,
        nsid=nsid,
        headers=request.headers.items(),
        read_chunk=read_chunk,
        query=request.raw_path.partition('?')[2],
        url=f'{request.scheme}://{request.host}{request.raw_path}',
        client=request.remote,
        raw=request,
    )


def _create_reader(request: web.Request) -> AsyncReadChunk:
    size: int = 0

    async def read_chunk() -> bytes:
        nonlocal size
        try:
            chunk = await request.content.readany()
            if not chunk and request.body_exists and size != request.content.total_bytes:
                # a middleware has read the body, and only request.read() keeps it
                chunk = b'' if size else await request.read()
                if not chunk:
                    raise body_already_read()

            size += len(chunk)
            return chunk
        except (OSError, web.PayloadAccessError, web.RequestPayloadError) as e:
            raise client_disconnected() from e

    return read_chunk


async def _serve_http(request: web.Request, nsid: str, respond: _Respond) -> web.StreamResponse:
    xrpc_request = build_request(request, nsid, _create_reader(request))

    async def exchange() -> web.StreamResponse:
        return await send_response(await respond(xrpc_request), request)

    return await _run_while_connected(exchange(), request, xrpc_request)


async def _serve_subscription(server: 'AsyncXrpcServer[t.Any]', request: web.Request, nsid: str) -> web.StreamResponse:
    xrpc_request = build_request(request, nsid, _create_reader(request))
    socket = _Socket(request)

    async def exchange() -> web.StreamResponse:
        await server.connect(xrpc_request, socket)
        return socket.response

    return await _run_while_connected(exchange(), request, xrpc_request)


async def _run_while_connected(
    exchange: t.Coroutine[t.Any, t.Any, web.StreamResponse], request: web.Request, xrpc_request: XrpcRequest
) -> web.StreamResponse:
    """Run an exchange and cancel it when the client disconnects, which aiohttp does not do by default."""
    task = asyncio.ensure_future(exchange)
    try:
        while request.transport is not None:
            await asyncio.wait({task}, timeout=_DISCONNECT_CHECK_INTERVAL)
            if task.done():
                return task.result()
    finally:
        xrpc_request.cancelled = not task.done()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    return web.Response(status=STATUS_CLIENT_CLOSED_REQUEST)


async def send_response(response: XrpcResponse, request: web.Request) -> web.StreamResponse:
    """Convert a response, and send its body when it comes in parts."""
    if isinstance(response.body, bytes):
        headers = CIMultiDict(response.headers.multi_items())
        return web.Response(status=response.status, headers=headers, body=response.body)

    stream = response.aiter_body()
    try:
        answer = web.StreamResponse(status=response.status, headers=CIMultiDict(response.headers.multi_items()))
        await answer.prepare(request)
        async for chunk in stream:
            await answer.write(chunk)
    finally:
        await stream.close()

    return answer


class _Socket(SubscriptionSocket):
    def __init__(self, request: web.Request) -> None:
        self._request = request
        self._websocket = web.WebSocketResponse()
        #: What the handler of the route returns.
        self.response: web.StreamResponse = self._websocket

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        self._websocket = web.WebSocketResponse(
            protocols=() if subprotocol is None else (subprotocol,),
            heartbeat=HEARTBEAT_INTERVAL,
            max_msg_size=MAX_MESSAGE_SIZE,
        )
        self.response = self._websocket
        await self._websocket.prepare(self._request)

    async def reject(self, response: XrpcResponse) -> None:
        self.response = await send_response(response, self._request)

    async def send(self, frame: Frame) -> None:
        if isinstance(frame, str):
            await self._websocket.send_str(frame)
        else:
            await self._websocket.send_bytes(frame)

    async def receive(self) -> t.Optional[Frame]:
        message = await self._websocket.receive()
        return message.data if message.type in (WSMsgType.TEXT, WSMsgType.BINARY) else None

    async def close(self, code: int, reason: str) -> None:
        await self._websocket.close(code=code, message=reason.encode('utf-8'))
