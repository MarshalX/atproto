"""BlackSheep adapter."""

import functools
import inspect
import typing as t

import typing_extensions as te

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    HTTP_METHODS,
    AsyncHttpRoutes,
    authenticate_route_async,
    check_async_handler,
    client_disconnected,
    get_raw_request,
    missing_framework,
    refuse_route,
    shut_down_after_failure,
)
from atproto_server.ext.asgi import (
    Receive,
    Scope,
    Send,
    build_request,
    encode_headers,
    serve_xrpc,
)

try:
    from blacksheep import Application, Content, Request, Response
    from blacksheep.exceptions import MessageAborted
except ImportError as e:
    raise missing_framework('blacksheep') from e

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

_XRPC_PREFIX: t.Final = '/xrpc'


def mount_xrpc(app: Application, server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    Middleware and CORS of the application do not apply to methods: use middleware and CORS of the server. Responses
    of the extra HTTP routes are sent whole.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server.
        server: Server with everything registered.
    """

    async def serve_method(scope: Scope, receive: Receive, send: Send) -> None:
        scope = _restore_path(scope)
        nsid = scope['path'].partition(f'{_XRPC_PREFIX}/')[2].rstrip('/')
        await serve_xrpc(server, nsid, scope, receive, send)

    async def start(_: Application) -> None:
        await server.startup()

    async def stop(_: Application) -> None:
        await server.shutdown()

    app.mount(_XRPC_PREFIX, serve_method)
    _add_http_routes(app, server)

    app.on_start += start
    app.on_stop += stop
    vars(app)['start'] = shut_down_after_failure(app.start, server)


def mount_oauth(app: Application, login: 'AsyncOAuthWebFlow') -> None:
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
    scope: t.Dict[str, t.Any] = get_raw_request(ctx, dict)
    request = Request.incoming(
        scope.get('method', 'GET'), scope['path'].encode('utf-8'), scope['query_string'], list(scope['headers'])
    )
    request.scope = t.cast('t.Any', scope)
    return request


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, handler: t.Callable[te.Concatenate[Request, _CredentialsT_co, _P], t.Awaitable[_ResultT]], /
    ) -> t.Callable[te.Concatenate[Request, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResultT, Response]]]: ...

    @t.overload
    def __call__(
        self, handler: t.Callable[te.Concatenate[_OwnerT, Request, _CredentialsT_co, _P], t.Awaitable[_ResultT]], /
    ) -> t.Callable[te.Concatenate[_OwnerT, Request, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResultT, Response]]]: ...


def require_auth(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The handler gets the credentials after the request.

    A method of a controller gets the same after ``self``.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(handler: t.Callable[..., t.Any]) -> t.Any:
        check_async_handler(handler)
        signature = inspect.signature(handler)
        # BlackSheep also knows a controller by this name
        position = 2 if next(iter(signature.parameters), '') == 'self' else 1

        @functools.wraps(handler)
        async def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
            request: Request = args[position - 1]
            try:
                xrpc_request = build_request(t.cast('t.Any', request.scope), '')
                credentials = await authenticate_route_async(auth, xrpc_request, lxm)
            except XrpcServerError as e:
                return _to_response(refuse_route(e))

            return await handler(*args[:position], credentials, *args[position:], **kwargs)

        # BlackSheep binds arguments by the signature, and it cannot bind the credentials
        vars(wrapper)['__signature__'] = _drop_parameter(signature, position)
        return wrapper

    return decorator


def _restore_path(scope: Scope) -> Scope:
    # BlackSheep before 2.5 removes the mount point from the path, and the server needs the whole URL
    if f'{_XRPC_PREFIX}/' in scope['path']:
        return scope

    raw_path = _XRPC_PREFIX.encode() + scope['raw_path']
    return {**scope, 'path': f'{_XRPC_PREFIX}{scope["path"]}', 'raw_path': raw_path}


def _drop_parameter(signature: inspect.Signature, position: int) -> inspect.Signature:
    parameters = list(signature.parameters.values())
    del parameters[position]
    return signature.replace(parameters=parameters)


def _to_response(response: 'XrpcResponse') -> Response:
    headers = [
        (name, value) for name, value in encode_headers(response) if name not in (b'content-type', b'content-length')
    ]
    content_type = response.headers.get('content-type', '').encode('latin-1')
    body = t.cast('bytes', response.body)
    return Response(response.status, headers, Content(content_type, body) if body else None)


def _add_http_routes(app: Application, server: AsyncHttpRoutes) -> None:
    for path in server.http_routes:
        for method in HTTP_METHODS:
            app.router.add(method, path, _create_route(server, path))


async def _stream_body(request: Request) -> t.AsyncIterator[bytes]:
    # middleware may have read the body, which BlackSheep keeps but does not stream again
    kept: t.Optional[bytes] = getattr(request.content, 'body', None)
    if kept is not None:
        yield kept
        return

    chunks: t.AsyncIterator[bytes] = t.cast('t.Any', request.stream())
    async for chunk in chunks:
        yield chunk


async def _read_whole(response: 'XrpcResponse') -> bytes:
    stream = response.aiter_body()
    try:
        return b''.join([chunk async for chunk in stream])
    finally:
        await stream.close()


def _create_route(server: AsyncHttpRoutes, path: str) -> t.Callable[[Request], t.Awaitable[Response]]:
    async def serve_route(request: Request) -> Response:
        chunks = _stream_body(request)

        async def read_chunk() -> bytes:
            try:
                async for chunk in chunks:
                    if chunk:
                        return chunk
            except MessageAborted:
                raise client_disconnected() from None

            return b''

        response = await server.handle_http_route(path, build_request(t.cast('t.Any', request.scope), '', read_chunk))
        if not isinstance(response.body, bytes):
            response.body = await _read_whole(response)

        return _to_response(response)

    return serve_route
