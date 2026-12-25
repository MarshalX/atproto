"""Quart adapter."""

import functools
import inspect
import typing as t

import typing_extensions as te

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    AsyncHttpRoutes,
    already_mounted,
    authenticate_route_async,
    check_async_handler,
    check_view,
    get_nsid,
    missing_framework,
    refuse_route,
    shut_down_after_failure,
)
from atproto_server.ext.asgi import Message, Receive, Scope, Send, build_request, get_path, serve_http_route, serve_xrpc

try:
    from quart import Quart, Response, has_request_context, has_websocket_context, request, session, websocket
    from quart.wrappers import Request, Websocket
    from werkzeug.datastructures import Headers
except ImportError as e:
    raise missing_framework('quart') from e

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.http import XrpcResponse

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_OwnerT = t.TypeVar('_OwnerT')
_ResultT = t.TypeVar('_ResultT')
_P = te.ParamSpec('_P')

_AsgiApp = t.Callable[[Scope, Receive, Send], t.Awaitable[None]]

_XRPC_PREFIX: t.Final = '/xrpc'
_EXTENSION: t.Final = 'atproto_server'


async def _refuse_messages(*_: object) -> t.Any:
    raise RuntimeError('Messages of the connection belong to the server')


def mount_xrpc(app: Quart, server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    ``current_app``, ``g``, ``session`` and ``request`` work in handlers of methods. Functions of
    ``before_request`` and ``after_request`` do not run for them: use middleware of the server. Paths of the server
    win over routes of the application.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server.
        server: Server with everything registered.

    Raises:
        :class:`RuntimeError`: The application already has a server.
    """
    if _EXTENSION in app.extensions:
        raise already_mounted()

    app.extensions[_EXTENSION] = server

    async def serve_method(scope: Scope, receive: Receive, send: Send) -> None:
        await serve_xrpc(server, get_nsid(get_path(scope), _XRPC_PREFIX), scope, receive, send)

    _intercept(app, lambda scope: get_path(scope).startswith(f'{_XRPC_PREFIX}/'), serve_method)
    _add_http_routes(app, server)
    app.before_serving(server.startup)
    app.after_serving(server.shutdown)
    vars(app)['startup'] = shut_down_after_failure(app.startup, server)


def mount_oauth(app: Quart, login: 'AsyncOAuthWebFlow') -> None:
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
    if not has_request_context():
        raise TypeError(f'{ctx.method.nsid} is not served over HTTP by Quart')

    current: Request = t.cast('t.Any', request)._get_current_object()
    return current


def get_websocket(ctx: 'Context[t.Any]') -> Websocket:
    """Get the connection of a subscription. Its messages belong to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method, or it is not a subscription.
    """
    if not has_websocket_context():
        raise TypeError(f'{ctx.method.nsid} is not served over WebSocket by Quart')

    current: Websocket = t.cast('t.Any', websocket)._get_current_object()
    return current


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, view: t.Callable[te.Concatenate[_CredentialsT_co, _P], t.Awaitable[_ResultT]], /
    ) -> t.Callable[_P, t.Coroutine[t.Any, t.Any, t.Union[_ResultT, Response]]]: ...

    @t.overload
    def __call__(
        self, view: t.Callable[te.Concatenate[_OwnerT, _CredentialsT_co, _P], t.Awaitable[_ResultT]], /
    ) -> t.Callable[te.Concatenate[_OwnerT, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResultT, Response]]]: ...


def require_auth(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The view gets the credentials first.

    A method of a class gets them after ``self``.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(view: t.Callable[..., t.Any]) -> t.Any:
        check_async_handler(view)
        check_view(view)

        @functools.wraps(view)
        async def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
            try:
                xrpc_request = build_request(t.cast('t.Any', request.scope), '')
                credentials = await authenticate_route_async(auth, xrpc_request, lxm)
            except XrpcServerError as e:
                return _to_response(refuse_route(e))

            # Quart passes arguments of a route by name, so a positional one can only be `self`
            return await view(*args, credentials, **kwargs)

        return wrapper

    return decorator


def _add_http_routes(app: Quart, server: AsyncHttpRoutes) -> None:
    async def serve(scope: Scope, receive: Receive, send: Send) -> None:
        await serve_http_route(server, get_path(scope), scope, receive, send)

    _intercept(app, lambda scope: scope['type'] == 'http' and get_path(scope) in server.http_routes, serve)


def _intercept(app: Quart, is_suitable: t.Callable[[Scope], bool], serve: _AsgiApp) -> None:
    """Serve some requests outside of the routing of Quart, but inside of its context."""
    serve_others = app.asgi_app

    async def asgi_app(scope: t.Any, receive: t.Any, send: t.Any) -> None:
        if scope['type'] == 'lifespan' or not is_suitable(scope):
            await serve_others(scope, receive, send)
            return

        async with _create_context(app, scope):
            await serve(scope, receive, _save_session(app, send) if scope['type'] == 'http' else send)

    vars(app)['asgi_app'] = asgi_app


def _save_session(app: Quart, send: Send) -> Send:
    """Send the changes of the session together with the response, as Quart does it for its own routes."""

    async def send_with_session(message: Message) -> None:
        if message['type'] == 'http.response.start':
            message = {**message, 'headers': [*message['headers'], *await _get_session_headers(app)]}

        await send(message)

    return send_with_session


async def _get_session_headers(app: Quart) -> t.List[t.Tuple[bytes, bytes]]:
    current: t.Any = t.cast('t.Any', session)._get_current_object()
    if app.session_interface.is_null_session(current):
        return []

    response = Response()
    await app.session_interface.save_session(app, current, response)
    headers = [(name.lower(), value) for name, value in response.headers.items()]
    return [(name.encode(), value.encode('latin-1')) for name, value in headers if name in ('set-cookie', 'vary')]


def _to_response(response: 'XrpcResponse') -> Response:
    return Response(t.cast('bytes', response.body), response.status, Headers(response.headers.multi_items()))


@functools.cache
def _get_websocket_callables() -> t.Dict[str, t.Any]:
    """Get what a connection needs besides its scope. Versions of Quart differ in it."""
    parameters = inspect.signature(Websocket).parameters
    return {name: _refuse_messages for name in ('receive', 'send', 'accept', 'close') if name in parameters}


def _create_context(app: Quart, scope: t.Any) -> t.AsyncContextManager[object]:
    headers = Headers((name.decode('latin-1'), value.decode('latin-1')) for name, value in scope['headers'])
    address = (get_path(scope), scope['query_string'])
    root_path, http_version = scope.get('root_path', ''), scope['http_version']

    if scope['type'] == 'websocket':
        connection = app.websocket_class(
            *address,
            scope['scheme'],
            headers,
            root_path,
            http_version,
            list(scope.get('subprotocols', [])),
            scope=scope,
            **_get_websocket_callables(),
        )
        return t.cast('t.AsyncContextManager[object]', app.websocket_context(connection))

    quart_request = app.request_class(
        scope['method'],
        scope['scheme'],
        *address,
        headers,
        root_path,
        http_version,
        scope,
        send_push_promise=_refuse_messages,
    )
    # nobody feeds this body, and waiting for it would never end
    quart_request.body.set_complete()
    # Quart does not annotate that a context may end without an exception
    return t.cast('t.AsyncContextManager[object]', app.request_context(quart_request))
