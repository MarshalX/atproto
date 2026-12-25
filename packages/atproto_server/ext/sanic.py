"""Sanic adapter, for its own server and for ASGI servers."""

import asyncio
import contextlib
import functools
import typing as t
from urllib.parse import unquote

import typing_extensions as te

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import InvalidRequestError, XrpcServerError
from atproto_server.ext import asgi
from atproto_server.ext._http import (
    HTTP_METHODS,
    AsyncHttpRoutes,
    authenticate_route_async,
    body_already_read,
    check_async_handler,
    missing_framework,
    refuse_route,
)
from atproto_server.http import Headers, XrpcRequest, XrpcResponse, close_body_async
from atproto_server.subscriptions import Frame, SubscriptionSocket

try:
    from sanic import HTTPResponse, Request, Sanic
    from sanic.compat import Header
    from sanic.exceptions import SanicException
except ImportError as e:
    raise missing_framework('sanic') from e

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow
    from atproto_server.context import Context

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_OwnerT = t.TypeVar('_OwnerT')
_ResultT = t.TypeVar('_ResultT')
_P = te.ParamSpec('_P')

_Respond = t.Callable[[XrpcRequest], t.Awaitable[XrpcResponse]]


def mount_xrpc(app: 'Sanic[t.Any, t.Any]', server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    ``RESPONSE_TIMEOUT`` of Sanic limits the time of methods too. Under an ASGI server, ``on_response`` middleware
    does not run for the paths of the server.

    Args:
        app: Application that is not started yet. Every worker of it also runs the lifespans of the server. When a
            listener added later fails to start, they finish under uvicorn as the event loop closes, and not at all on
            Sanic's own server.
        server: Server with everything registered.
    """

    async def serve_method(request: Request, nsid: str = '') -> None:
        nsid = unquote(nsid).rstrip('/')
        if app.asgi:
            transport = t.cast('t.Any', request.transport)
            await asgi.serve_xrpc(server, nsid, transport.scope, _create_receive(request), transport.send)
        elif _is_websocket(request):
            await _serve_subscription(server, request, nsid)
        else:
            await _serve_http(request, nsid, server.handle)

    async def start(_: t.Any) -> None:
        await server.startup()

    async def stop(_: t.Any) -> None:
        await server.shutdown()

    _add_route(app, serve_method, '/xrpc/<nsid:path>', 'xrpc')
    _add_route(app, serve_method, '/xrpc/', 'xrpc_root')
    _add_http_routes(app, server)

    app.enable_websocket()
    app.before_server_start(start)
    app.after_server_stop(stop)


def mount_oauth(app: 'Sanic[t.Any, t.Any]', login: 'AsyncOAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application that is not started yet.
        login: Login with everything configured.
    """
    _add_http_routes(app, login)


def get_request(ctx: 'Context[t.Any]') -> Request:
    """Get the request of a method, or the handshake of a subscription. Its body belongs to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method.
    """
    try:
        return Request.get_current()
    except SanicException:
        raise TypeError(f'{ctx.method.nsid} is not served by Sanic') from None


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, handler: t.Callable[te.Concatenate[Request, _CredentialsT_co, _P], t.Awaitable[_ResultT]], /
    ) -> t.Callable[te.Concatenate[Request, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResultT, HTTPResponse]]]: ...

    @t.overload
    def __call__(
        self, handler: t.Callable[te.Concatenate[_OwnerT, Request, _CredentialsT_co, _P], t.Awaitable[_ResultT]], /
    ) -> t.Callable[
        te.Concatenate[_OwnerT, Request, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResultT, HTTPResponse]]
    ]: ...


def require_auth(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The handler gets the credentials after the request.

    A method of a class gets the same after ``self``.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(handler: t.Callable[..., t.Any]) -> t.Any:
        check_async_handler(handler)

        @functools.wraps(handler)
        async def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
            # Sanic passes arguments of a route by name, so the request is the last positional one
            request: Request = args[-1]
            try:
                credentials = await authenticate_route_async(auth, _build_request(request, ''), lxm)
            except XrpcServerError as e:
                response = refuse_route(e)
                return HTTPResponse(
                    t.cast('bytes', response.body), response.status, t.cast('t.Any', response.headers.multi_items())
                )

            return await handler(*args, credentials, **kwargs)

        return wrapper

    return decorator


def _add_route(app: 'Sanic[t.Any, t.Any]', handler: t.Callable[..., t.Any], path: str, name: str) -> None:
    # otherwise Sanic wants a response object from a handler that has already sent everything
    vars(handler)['is_websocket'] = True
    app.add_route(handler, path, methods=HTTP_METHODS, name=name, stream=True, strict_slashes=True)


def _add_http_routes(app: 'Sanic[t.Any, t.Any]', server: AsyncHttpRoutes) -> None:
    for path in server.http_routes:
        _add_route(app, _create_route(app, server, path), path, f'xrpc_http_route_{path.encode().hex()}')


def _create_route(
    app: 'Sanic[t.Any, t.Any]', server: AsyncHttpRoutes, path: str
) -> t.Callable[[Request], t.Awaitable[None]]:
    async def serve_route(request: Request) -> None:
        if app.asgi:
            transport = t.cast('t.Any', request.transport)
            await asgi.serve_http_route(server, path, transport.scope, _create_receive(request), transport.send)
        else:
            await _serve_http(request, '', lambda xrpc_request: server.handle_http_route(path, xrpc_request))

    return serve_route


def _is_websocket(request: Request) -> bool:
    return request.method == 'GET' and request.headers.get('upgrade', '').lower() == 'websocket'


def _build_request(request: Request, nsid: str) -> XrpcRequest:
    raw_url = request.raw_url.decode('latin-1')
    return XrpcRequest(
        method=request.method,
        nsid=nsid,
        headers=Headers(request.headers.items()),
        read_chunk=_create_reader(request),
        query=raw_url.partition('?')[2],
        url=f'{request.scheme}://{request.host}{raw_url}',
        client=request.ip or None,
        raw=request,
    )


def _create_receive(request: Request) -> asgi.Receive:
    receive: asgi.Receive = t.cast('t.Any', request.transport).receive
    if t.cast('t.Any', request.stream).request_body or _is_websocket(request):
        return receive
    if request.body or not _has_body(request):
        return asgi.replay_body(receive, request.body)

    async def refuse_to_receive() -> t.NoReturn:
        raise body_already_read()

    return refuse_to_receive


def _has_body(request: Request) -> bool:
    return 'transfer-encoding' in request.headers or request.headers.get('content-length', '0') != '0'


def _create_reader(request: Request) -> t.Callable[[], t.Awaitable[bytes]]:
    stream = t.cast('t.Any', request.stream)
    kept: t.Optional[bytes] = request.body
    is_consumed = not kept and not stream.request_body and _has_body(request)

    async def read_chunk() -> bytes:
        nonlocal kept
        if is_consumed:
            raise body_already_read()
        if kept:
            chunk, kept = kept, None
            return chunk

        try:
            while stream.request_body:
                part: t.Optional[bytes] = await stream.read()
                if part:
                    return part
        except SanicException as e:
            raise InvalidRequestError(str(e), status=e.status_code) from e

        return b''

    return read_chunk


async def _serve_http(request: Request, nsid: str, respond: _Respond) -> None:
    xrpc_request = _build_request(request, nsid)
    with _cancel_on_disconnect(xrpc_request):
        await _send_response(request, await respond(xrpc_request))


@contextlib.contextmanager
def _cancel_on_disconnect(xrpc_request: XrpcRequest) -> t.Generator[None, None, None]:
    """Tell threads that the client is gone. Sanic itself cancels only the handler."""
    try:
        yield
    except asyncio.CancelledError:
        xrpc_request.cancelled = True
        raise


class _ResponseHeaders(Header):
    """Headers without the text ``None`` that Sanic sends as the type of a response without one."""

    @te.override
    def setdefault(self, key: str, default: t.Any = None) -> t.Any:
        return None if default is None else super().setdefault(key, default)


async def _send_response(request: Request, response: XrpcResponse) -> None:
    try:
        await _send_parts(request, response)
    finally:
        await close_body_async(response.body)


async def _send_parts(request: Request, response: XrpcResponse) -> None:
    answer: t.Any = await request.respond(
        status=response.status, headers=Header(response.headers.multi_items()), content_type=None
    )
    answer.headers = _ResponseHeaders(answer.headers.items())
    if isinstance(response.body, bytes):
        await answer.send(response.body, end_stream=True)
        return

    try:
        async for chunk in response.aiter_body():
            await answer.send(chunk)
    except Exception:
        # Sanic would finish the body, and the client would take it for a complete one
        t.cast('asyncio.Transport', request.transport).abort()
        raise

    await answer.eof()


async def _serve_subscription(server: 'AsyncXrpcServer[t.Any]', request: Request, nsid: str) -> None:
    await server.connect(_build_request(request, nsid), _Socket(request))


class _Socket(SubscriptionSocket):
    def __init__(self, request: Request) -> None:
        self._request = request
        self._ws: t.Any = None

    @te.override
    async def accept(self, subprotocol: t.Optional[str]) -> None:
        protocol = t.cast('t.Any', self._request.transport).get_protocol()
        self._ws = await protocol.websocket_handshake(self._request, [subprotocol] if subprotocol else None)

    @te.override
    async def reject(self, response: XrpcResponse) -> None:
        await _send_response(self._request, response)

    @te.override
    async def send(self, frame: Frame) -> None:
        await self._ws.send(frame)

    @te.override
    async def receive(self) -> t.Optional[Frame]:
        message: t.Optional[Frame] = await self._ws.recv()
        return message

    @te.override
    async def close(self, code: int, reason: str) -> None:
        await self._ws.close(code, reason)
