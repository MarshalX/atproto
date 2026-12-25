"""Falcon adapter, for WSGI and ASGI applications."""

import asyncio
import functools
import re
import typing as t

import typing_extensions as te

from atproto_server._calls import is_async_callable
from atproto_server.async_server import AsyncXrpcServer
from atproto_server.auth.base import AnyAuth, Auth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext import asgi, wsgi
from atproto_server.ext._http import (
    AsyncHttpRoutes,
    HttpRoutes,
    SubscriptionsMode,
    already_mounted,
    authenticate_route,
    authenticate_route_async,
    body_already_read,
    check_subscriptions,
    get_raw_request,
    missing_framework,
    refuse_route,
)
from atproto_server.http import XrpcRequest, XrpcResponse
from atproto_server.subscriptions import CLOSE_POLICY_VIOLATION, Frame, SubscriptionSocket

try:
    import falcon
    import falcon.asgi
except ImportError as e:
    raise missing_framework('falcon') from e

if t.TYPE_CHECKING:
    from atproto_server.auth.oauth import AsyncOAuthWebFlow, OAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.server import XrpcServer

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_ResourceT = t.TypeVar('_ResourceT')
_P = te.ParamSpec('_P')

_XRPC_PATH: t.Final = re.compile(r'/xrpc/(?P<nsid>.*)', re.DOTALL)
_REQUEST_KEY: t.Final = 'atproto_server.falcon_request'


@t.overload
def mount_xrpc(
    app: 'falcon.asgi.App[t.Any, t.Any]',
    server: 'AsyncXrpcServer[t.Any]',
) -> None: ...


@t.overload
def mount_xrpc(
    app: 'falcon.App[t.Any, t.Any]', server: 'XrpcServer[t.Any]', *, subscriptions: SubscriptionsMode = 'raise'
) -> None: ...


def mount_xrpc(app: t.Any, server: t.Any, *, subscriptions: SubscriptionsMode = 'raise') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    Routes of the application win over paths of the server.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server: ``falcon.asgi.App`` with
            its own, ``falcon.App`` from the first request to the end of the process. In ``falcon.asgi.App`` they
            finish only when the event loop closes if middleware added later fails to start.
        server: Asynchronous server for ``falcon.asgi.App``, synchronous one for ``falcon.App``.
        subscriptions: What to do with subscriptions, which ``falcon.App`` cannot serve.

    Raises:
        :class:`TypeError`: One of the application and the server is asynchronous, and another is not.
        :class:`RuntimeError`: The application already has a server, or subscriptions are registered and not skipped.
    """
    if isinstance(app, falcon.asgi.App) != isinstance(server, AsyncXrpcServer):
        raise TypeError('AsyncXrpcServer needs falcon.asgi.App, and XrpcServer needs falcon.App')
    if any(sink[0] is _XRPC_PATH for sink in app._sinks):
        raise already_mounted()

    if isinstance(server, AsyncXrpcServer):
        _mount_async(app, server)
    else:
        check_subscriptions(server, subscriptions)
        _mount_sync(app, server)


@t.overload
def mount_oauth(app: 'falcon.asgi.App[t.Any, t.Any]', login: 'AsyncOAuthWebFlow') -> None: ...


@t.overload
def mount_oauth(app: 'falcon.App[t.Any, t.Any]', login: 'OAuthWebFlow') -> None: ...


def mount_oauth(app: t.Any, login: t.Any) -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application that is not started yet.
        login: ``AsyncOAuthWebFlow`` for ``falcon.asgi.App``, ``OAuthWebFlow`` for ``falcon.App``.

    Raises:
        :class:`TypeError`: One of the application and the login is asynchronous, and another is not.
    """
    is_async = is_async_callable(login.handle_http_route)
    if isinstance(app, falcon.asgi.App) != is_async:
        raise TypeError('AsyncOAuthWebFlow needs falcon.asgi.App, and OAuthWebFlow needs falcon.App')

    if is_async:
        _add_async_http_routes(app, login)
    else:
        _count_input_of(app)
        _add_http_routes(app, login)


@t.overload
def get_request(ctx: 'Context[t.Any]') -> falcon.Request: ...


@t.overload
def get_request(ctx: 'Context[t.Any]', request_type: t.Type[falcon.asgi.Request]) -> falcon.asgi.Request: ...


def get_request(ctx: 'Context[t.Any]', request_type: t.Type[falcon.Request] = falcon.Request) -> falcon.Request:
    """Get the request of a method, or the handshake of a subscription. Its body belongs to the server.

    Args:
        ctx: Context of the method.
        request_type: Pass ``falcon.asgi.Request`` in an asynchronous application to get this type.

    Raises:
        :class:`TypeError`: Another framework or another kind of application serves the method.
    """
    raw = ctx.request.raw
    request: object = raw.get(_REQUEST_KEY) if isinstance(raw, dict) else None
    if isinstance(request, request_type):
        return request

    return get_raw_request(ctx, request_type)


class _Guard(t.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self,
        responder: t.Callable[
            te.Concatenate[_ResourceT, falcon.asgi.Request, falcon.asgi.Response, _CredentialsT_co, _P],
            t.Coroutine[t.Any, t.Any, None],
        ],
    ) -> t.Callable[
        te.Concatenate[_ResourceT, falcon.asgi.Request, falcon.asgi.Response, _P], t.Coroutine[t.Any, t.Any, None]
    ]: ...

    @t.overload
    def __call__(
        self,
        responder: t.Callable[te.Concatenate[_ResourceT, falcon.Request, falcon.Response, _CredentialsT_co, _P], None],
    ) -> t.Callable[te.Concatenate[_ResourceT, falcon.Request, falcon.Response, _P], None]: ...


def require_auth(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route.

    The responder gets the credentials after the response::

        @require_auth(auth, lxm='com.example.me')
        def on_get(self, req: Request, resp: Response, user: ServiceCredentials) -> None: ...

    Args:
        auth: Kind of authentication. A synchronous responder needs a synchronous one.
        lxm: Method that a service token must be issued for.
    """

    def decorator(responder: t.Any) -> t.Any:
        if is_async_callable(responder):
            return _guard_async(responder, auth, lxm)
        if not isinstance(auth, Auth):
            raise TypeError('Synchronous responder needs a synchronous kind of authentication')

        return _guard_sync(responder, auth, lxm)

    return decorator


def _guard_sync(responder: t.Callable[..., None], auth: Auth[t.Any], lxm: str) -> t.Callable[..., None]:
    @functools.wraps(responder)
    def wrapper(resource: object, req: falcon.Request, resp: falcon.Response, *args: t.Any, **kwargs: t.Any) -> None:
        try:
            credentials = authenticate_route(auth, wsgi.build_request(req.env, ''), lxm)
        except XrpcServerError as e:
            _fill_response(resp, refuse_route(e))
            return

        responder(resource, req, resp, credentials, *args, **kwargs)

    return wrapper


def _guard_async(
    responder: t.Callable[..., t.Awaitable[None]], auth: AnyAuth[t.Any], lxm: str
) -> t.Callable[..., t.Awaitable[None]]:
    @functools.wraps(responder)
    async def wrapper(
        resource: object, req: falcon.asgi.Request, resp: falcon.asgi.Response, *args: t.Any, **kwargs: t.Any
    ) -> None:
        try:
            credentials = await authenticate_route_async(auth, asgi.build_request(req.scope, ''), lxm)
        except XrpcServerError as e:
            _fill_response(resp, refuse_route(e))
            return

        await responder(resource, req, resp, credentials, *args, **kwargs)

    return wrapper


def _match_path(path: str) -> t.Pattern[str]:
    return re.compile(rf'{re.escape(path)}\Z')


def _fill_response(resp: falcon.Response, response: XrpcResponse) -> None:
    """Copy everything but a body in parts."""
    _fill_head(resp, response.status, wsgi.get_headers(response))
    if isinstance(response.body, bytes):
        resp.data = response.body


def _fill_head(resp: falcon.Response, status: int, headers: t.Iterable[t.Tuple[str, str]]) -> None:
    resp.status = falcon.code_to_http_status(status)
    for name, value in headers:
        resp.append_header(name, value)


def _mount_sync(app: 'falcon.App[t.Any, t.Any]', server: 'XrpcServer[t.Any]') -> None:
    lifespan = wsgi.WsgiLifespan(server)

    def serve_method(req: falcon.Request, resp: falcon.Response, nsid: str) -> None:
        lifespan.start()
        _serve_sync(req, resp, nsid.rstrip('/'), server.handle)

    _count_input_of(app)
    app.add_sink(t.cast('t.Any', serve_method), _XRPC_PATH)
    _add_http_routes(app, server, lifespan.start)


def _count_input_of(app: t.Any) -> None:
    create_request: t.Callable[..., falcon.Request] = app._request_type

    def create_counted_request(environ: t.Dict[str, t.Any], **options: t.Any) -> falcon.Request:
        wsgi.count_input(environ)
        return create_request(environ, **options)

    app._request_type = create_counted_request


def _add_http_routes(
    app: 'falcon.App[t.Any, t.Any]', server: HttpRoutes, start: t.Optional[t.Callable[[], None]] = None
) -> None:
    def create_route(path: str) -> t.Callable[..., None]:
        def serve_route(req: falcon.Request, resp: falcon.Response) -> None:
            if start is not None:
                start()
            _serve_sync(req, resp, '', lambda request: server.handle_http_route(path, request))

        return serve_route

    for path in server.http_routes:
        app.add_sink(create_route(path), _match_path(path))


def _serve_sync(
    req: falcon.Request, resp: falcon.Response, nsid: str, respond: t.Callable[[XrpcRequest], XrpcResponse]
) -> None:
    request = wsgi.build_request(req.env, nsid)
    request.raw = req

    response = respond(request)
    _fill_response(resp, response)
    if not isinstance(response.body, bytes):
        resp.stream = t.cast('t.Any', wsgi.WsgiBody(request, response.iter_body()))


def _mount_async(app: 'falcon.asgi.App[t.Any, t.Any]', server: 'AsyncXrpcServer[t.Any]') -> None:
    async def serve_method(req: falcon.asgi.Request, resp: t.Any, ws: t.Any = None, nsid: str = '') -> None:
        nsid = nsid.rstrip('/')
        scope = {**req.scope, _REQUEST_KEY: req}

        if scope['type'] == 'websocket':
            # Falcon 4.0 passes the connection in place of the response
            await server.connect(asgi.build_request(scope, nsid), _Socket(ws or resp))
        else:
            await _exchange(req, resp, functools.partial(asgi.serve_xrpc, server, nsid, scope))

    app.add_sink(t.cast('t.Any', serve_method), _XRPC_PATH)
    _add_async_http_routes(app, server)
    app.add_middleware(t.cast('t.Any', _Lifespan(server)))


def _add_async_http_routes(app: 'falcon.asgi.App[t.Any, t.Any]', server: AsyncHttpRoutes) -> None:
    def create_route(path: str) -> t.Callable[..., t.Awaitable[None]]:
        async def serve_route(req: falcon.asgi.Request, resp: t.Any, ws: t.Any = None) -> None:
            scope = {**req.scope, _REQUEST_KEY: req}
            if scope['type'] == 'http':
                await _exchange(req, resp, functools.partial(asgi.serve_http_route, server, path, scope))

        return serve_route

    for path in server.http_routes:
        app.add_sink(t.cast('t.Any', create_route(path)), _match_path(path))


class _Lifespan:
    def __init__(self, server: 'AsyncXrpcServer[t.Any]') -> None:
        self._server = server

    async def process_startup(self, scope: t.Any, event: t.Any) -> None:
        await self._server.startup()

    async def process_shutdown(self, scope: t.Any, event: t.Any) -> None:
        await self._server.shutdown()


async def _exchange(
    req: falcon.asgi.Request,
    resp: falcon.asgi.Response,
    serve: t.Callable[[asgi.Receive, asgi.Send], t.Awaitable[None]],
) -> None:
    """Answer a request in a task that stops on a disconnect, which Falcon does not watch."""
    messages = _Messages()
    task = asyncio.ensure_future(messages.produce(serve(_create_receive(req), messages.send)))
    body = _Body(messages, task)
    try:
        start = await messages.get()
        first = None if start is None else await messages.get()
        if start is None or first is None:
            await task
            return

        headers = [(name.decode('latin-1'), value.decode('latin-1')) for name, value in start['headers']]
        _fill_head(resp, start['status'], headers)

        if first.get('more_body', False):
            body.first = first
            resp.stream = body
        else:
            resp.data = first['body']
            await task
    except BaseException:
        await body.close()
        raise


def _create_receive(req: falcon.asgi.Request) -> asgi.Receive:
    # Falcon hides a disconnect from readers of its own stream
    first: t.Optional[t.Any] = req._first_event
    size = req.stream.tell()
    is_consumed = size > len(first.get('body', b'') if first else b'') or (req.stream.eof and size > 0)

    async def receive() -> t.Any:
        nonlocal first
        if is_consumed:
            raise body_already_read()

        event, first = first, None
        return await req._receive() if event is None else event

    return receive


class _Messages:
    """ASGI messages on their way to Falcon, one at a time. :obj:`None` is the end."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[t.Optional[asgi.Message]] = asyncio.Queue(maxsize=1)

    async def produce(self, source: t.Awaitable[None]) -> None:
        try:
            await source
        except Exception:
            await self._queue.put(None)
            raise

        await self._queue.put(None)

    async def send(self, message: asgi.Message) -> None:
        await self._queue.put(message)

    async def get(self) -> t.Optional[asgi.Message]:
        return await self._queue.get()


class _Body:
    first: t.Optional[asgi.Message] = None

    def __init__(self, messages: _Messages, task: 'asyncio.Future[None]') -> None:
        self._messages = messages
        self._task = task

    def __aiter__(self) -> te.Self:
        return self

    async def __anext__(self) -> bytes:
        message, self.first = self.first, None
        if message is None:
            message = await self._messages.get()
        if message is None:
            await self._task
            raise StopAsyncIteration

        chunk: bytes = message['body']
        return chunk

    async def close(self) -> None:
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)


class _Socket(SubscriptionSocket):
    def __init__(self, ws: falcon.asgi.WebSocket) -> None:
        self._ws = ws

    @te.override
    async def accept(self, subprotocol: t.Optional[str]) -> None:
        await self._ws.accept(subprotocol)

    @te.override
    async def reject(self, response: XrpcResponse) -> None:
        await self._ws.close(CLOSE_POLICY_VIOLATION)

    @te.override
    async def send(self, frame: Frame) -> None:
        if isinstance(frame, str):
            await self._ws.send_text(frame)
        else:
            await self._ws.send_data(frame)

    @te.override
    async def receive(self) -> t.Optional[Frame]:
        try:
            return await self._ws.receive_text()
        except falcon.PayloadTypeError:
            # the message was binary, and its content does not matter
            return b''
        except falcon.WebSocketDisconnected:
            return None

    @te.override
    async def close(self, code: int, reason: str) -> None:
        await self._ws.close(code, reason)
