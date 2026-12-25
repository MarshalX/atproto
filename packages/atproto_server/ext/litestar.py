"""Litestar adapter."""

import typing as t

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    AsyncHttpRoutes,
    already_mounted,
    authenticate_route_async,
    get_nsid,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.asgi import build_request, get_scope, replay_body, serve_http_route, serve_xrpc

try:
    from litestar import Litestar, Request, WebSocket
    from litestar.di import Provide
    from litestar.exceptions import HTTPException
    from litestar.handlers import ASGIRouteHandler
    from litestar.response import Response
    from litestar.types import Empty, Receive, Scope, Send
    from litestar.utils.scope.state import ScopeState
except ImportError as e:
    raise missing_framework('litestar') from e

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow
    from atproto_server.context import Context

_XRPC_PREFIX: t.Final = '/xrpc'


def mount_xrpc(app: Litestar, server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    The CSRF protection of Litestar skips them, and its authentication middleware skips the methods.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server.
        server: Server with everything registered.

    Raises:
        :class:`RuntimeError`: The application already has a server.
    """
    if any(route.path == _XRPC_PREFIX for route in app.routes):
        raise already_mounted()

    @_RouteHandler(_XRPC_PREFIX, is_mount=True, copy_scope=True, exclude_from_csrf=True, exclude_from_auth=True)
    async def serve_method(scope: Scope, receive: Receive, send: Send) -> None:
        connection: t.Any = (scope, _create_receive(scope, receive), send)
        await serve_xrpc(server, get_nsid(scope['path'], ''), *connection)

    app.register(serve_method)
    _add_http_routes(app, server)

    app.exception_handlers[_RefusedError] = _answer_refusal
    app.on_startup.append(server.startup)
    app.on_shutdown.append(server.shutdown)


def mount_oauth(app: Litestar, login: 'AsyncOAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    The CSRF protection of Litestar skips them, as the login itself checks where a request comes from.

    Args:
        app: Application that is not started yet.
        login: Login with everything configured.
    """
    _add_http_routes(app, login)


def get_request(ctx: 'Context[t.Any]') -> 'Request[t.Any, t.Any, t.Any]':
    """Get the request that a query or a procedure serves. Its body belongs to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method, or it is a subscription.
    """
    return Request(t.cast('t.Any', get_scope(ctx, 'http')))


def get_websocket(ctx: 'Context[t.Any]') -> 'WebSocket[t.Any, t.Any, t.Any]':
    """Get the connection of a subscription. Its messages belong to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method, or it is not a subscription.
    """
    return WebSocket(t.cast('t.Any', get_scope(ctx, 'websocket')))


def provide(auth: AnyAuth[t.Any], *, lxm: str = '') -> Provide:
    """Authenticate callers of an ordinary route.

    The handler gets the credentials through the dependencies of Litestar::

        @get('/me', dependencies={'user': provide(auth, lxm='com.example.me')})
        async def me(user: ServiceCredentials) -> str: ...

    In an application without :func:`mount_xrpc` a refusal has the body of other errors of Litestar.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    async def authenticate(scope: Scope) -> t.Any:
        try:
            return await authenticate_route_async(auth, build_request(t.cast('t.Any', scope), ''), lxm)
        except XrpcServerError as e:
            raise _RefusedError(e) from e

    return Provide(authenticate)


class _RefusedError(HTTPException):
    def __init__(self, error: XrpcServerError) -> None:
        super().__init__(
            detail=error.public_message,
            status_code=error.status,
            headers=dict(error.headers),
            extra={'error': error.error},
        )
        self.response = refuse_route(error)


def _answer_refusal(_: t.Any, error: _RefusedError) -> 'Response[t.Any]':
    response = error.response
    headers = {name: value for name, value in response.headers.items() if name != 'content-type'}
    return Response(
        response.body, status_code=response.status, headers=headers, media_type=response.headers['content-type']
    )


def _add_http_routes(app: Litestar, server: AsyncHttpRoutes) -> None:
    for path in server.http_routes:
        app.register(_create_route(server, path))


def _create_route(server: AsyncHttpRoutes, path: str) -> ASGIRouteHandler:
    @_RouteHandler(path, copy_scope=True, exclude_from_csrf=True)
    async def serve_route(scope: Scope, receive: Receive, send: Send) -> None:
        connection: t.Any = (scope, _create_receive(scope, receive), send)
        await serve_http_route(server, path, *connection)

    return serve_route


class _RouteHandler(ASGIRouteHandler):
    """Handler whose body middleware can read. Litestar then asks for the limit, which only its HTTP handlers have."""

    def resolve_request_max_body_size(self) -> t.Optional[int]:
        for layer in reversed(self.ownership_layers):
            limit: t.Any = getattr(layer, 'request_max_body_size', Empty)
            if limit is not Empty:
                return t.cast('t.Optional[int]', limit)

        return None


def _create_receive(scope: Scope, receive: Receive) -> t.Any:
    # Litestar keeps a body that middleware has read
    body = ScopeState.from_scope(scope).body
    return replay_body(t.cast('t.Any', receive), body) if isinstance(body, bytes) else receive
