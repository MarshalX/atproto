"""Starlette adapter."""

import contextlib
import functools
import re
import typing as t

import typing_extensions as te

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    AsyncHttpRoutes,
    already_mounted,
    authenticate_route_async,
    check_async_handler,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.asgi import (
    Receive,
    Scope,
    Send,
    build_request,
    encode_headers,
    get_scope,
    serve_http_route,
    serve_xrpc,
)

try:
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.routing import Route, WebSocketRoute
    from starlette.websockets import WebSocket
except ImportError as e:
    raise missing_framework('starlette') from e

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.http import XrpcResponse

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_OwnerT = t.TypeVar('_OwnerT')
_ResponseT = t.TypeVar('_ResponseT', bound=Response)

_XRPC_PATH: t.Final = '/xrpc/{nsid:path}'


def mount_xrpc(app: Starlette, server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server, unless it is itself mounted
            into another application, which does not start it.
        server: Server with everything registered.

    Raises:
        :class:`RuntimeError`: The application already has a server.
    """
    if any(getattr(route, 'path', None) == _XRPC_PATH for route in app.router.routes):
        raise already_mounted()

    async def serve_method(scope: Scope, receive: Receive, send: Send) -> None:
        await serve_xrpc(server, scope['path_params']['nsid'].rstrip('/'), scope, receive, send)

    endpoint = _Endpoint(serve_method)
    for route in (Route(_XRPC_PATH, endpoint, name='xrpc'), WebSocketRoute(_XRPC_PATH, endpoint, name='xrpc')):
        _add_route(app, route, '/xrpc/(?P<nsid>.*)')

    _add_http_routes(app, server)
    _add_lifespan(app, server)


def mount_oauth(app: Starlette, login: 'AsyncOAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application that is not started yet.
        login: Login with everything configured.
    """
    _add_http_routes(app, login)


def get_request(ctx: 'Context[t.Any]') -> Request:
    """Get the request that a query or a procedure serves. Its body belongs to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method, or it is a subscription.
    """
    return Request(get_scope(ctx, 'http'))


def get_websocket(ctx: 'Context[t.Any]') -> WebSocket:
    """Get the connection of a subscription. Its messages belong to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method, or it is not a subscription.
    """
    return WebSocket(get_scope(ctx, 'websocket'), _refuse_messages, _refuse_messages)


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, endpoint: t.Callable[[Request, _CredentialsT_co], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[[Request], t.Coroutine[t.Any, t.Any, Response]]: ...

    @t.overload
    def __call__(
        self, endpoint: t.Callable[[_OwnerT, Request, _CredentialsT_co], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[[_OwnerT, Request], t.Coroutine[t.Any, t.Any, Response]]: ...


def require_auth(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The endpoint gets the credentials after the request.

    A method of a class gets the same after ``self``.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(endpoint: t.Callable[..., t.Any]) -> t.Any:
        check_async_handler(endpoint)

        @functools.wraps(endpoint)
        async def wrapper(*args: t.Any) -> Response:
            request: Request = args[-1]
            try:
                credentials = await authenticate_route_async(auth, build_request(request.scope, ''), lxm)
            except XrpcServerError as e:
                return to_response(refuse_route(e))

            return t.cast('Response', await endpoint(*args, credentials))

        return wrapper

    return decorator


def to_response(response: 'XrpcResponse') -> Response:
    """Convert a response whose body is :obj:`bytes`."""
    converted = Response(response.body, response.status)
    converted.raw_headers = encode_headers(response)
    return converted


class _Endpoint:
    """ASGI application as an endpoint. Starlette takes a function for a handler of its requests."""

    def __init__(self, serve: t.Callable[[Scope, Receive, Send], t.Awaitable[None]]) -> None:
        self._serve = serve

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._serve(scope, receive, send)


def _add_http_routes(app: Starlette, server: AsyncHttpRoutes) -> None:
    for path in server.http_routes:
        endpoint = _Endpoint(functools.partial(serve_http_route, server, path))
        _add_route(app, Route(path, endpoint), re.escape(path))


def _add_route(app: Starlette, route: t.Union[Route, WebSocketRoute], pattern: str) -> None:
    # patterns of Starlette ignore a line break at the end of a path
    route.path_regex = re.compile(rf'{pattern}\Z', re.DOTALL)
    app.router.routes.append(route)


def _add_lifespan(app: Starlette, server: 'AsyncXrpcServer[t.Any]') -> None:
    run_app_lifespan = app.router.lifespan_context

    @contextlib.asynccontextmanager
    async def lifespan(app: t.Any) -> t.AsyncGenerator[t.Any, None]:
        await server.startup()
        try:
            async with run_app_lifespan(app) as state:
                yield state
        finally:
            await server.shutdown()

    app.router.lifespan_context = lifespan


async def _refuse_messages(*_: object) -> t.NoReturn:
    raise RuntimeError('Messages of the connection belong to the server')
