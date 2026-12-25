"""Django adapter."""

import asyncio
import functools
import inspect
import io
import re
import typing as t
from collections import abc
from http import HTTPStatus

import typing_extensions as te

from atproto_server.async_server import AsyncXrpcServer
from atproto_server.auth.base import AnyAuth, AsyncAuth, Auth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext import wsgi
from atproto_server.ext._http import (
    BODY_CHUNK_SIZE,
    SubscriptionsMode,
    already_mounted,
    authenticate_route,
    authenticate_route_async,
    body_already_read,
    check_subscriptions,
    client_disconnected,
    get_nsid,
    get_raw_request,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.asgi import Message, Receive, Scope, Send, get_path
from atproto_server.http import AsyncReadChunk, AsyncResponseStream, ReadChunk, XrpcRequest, XrpcResponse

try:
    from asgiref.sync import async_to_sync, iscoroutinefunction
    from django.core.handlers.asgi import ASGIRequest
    from django.core.handlers.wsgi import WSGIRequest
    from django.db import connections, transaction
    from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
    from django.http.response import HttpResponseBase
    from django.urls import re_path
    from django.utils.decorators import method_decorator
except ImportError as e:
    raise missing_framework('django') from e

if t.TYPE_CHECKING:
    from atproto_server.auth.oauth import AsyncOAuthWebFlow, OAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.server import XrpcServer

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_RequestT = t.TypeVar('_RequestT', bound=HttpRequest)
_ResponseT = t.TypeVar('_ResponseT', bound=HttpResponseBase)
_P = te.ParamSpec('_P')

_AsgiApplication = t.Callable[[Scope, Receive, Send], t.Awaitable[None]]
_View = t.Callable[..., t.Any]
_Respond = t.Callable[[XrpcRequest], t.Any]

_BODIES_KEY: t.Final = 'atproto_server.bodies'
_XRPC_PATTERN: t.Final = r'^xrpc/(?P<nsid>(?s:.*))\Z'


def mount_xrpc(
    urlpatterns: t.List[t.Any],
    server: 't.Union[XrpcServer[t.Any], AsyncXrpcServer[t.Any]]',
    *,
    subscriptions: SubscriptionsMode = 'raise',
) -> None:
    """Add the methods and the extra HTTP routes of a server to URL patterns.

    ``AsyncXrpcServer`` is for projects under ASGI. Its subscriptions need :func:`wrap_asgi_application`.

    CSRF protection and ``LoginRequiredMiddleware`` skip these views. With ``ATOMIC_REQUESTS``, an error response of
    ``XrpcServer`` rolls the transaction back, and ``AsyncXrpcServer`` runs without a transaction.

    Lifespans of the server start with the first request. Those of ``XrpcServer`` end when the process exits, and those
    of ``AsyncXrpcServer`` only behind :func:`wrap_asgi_application`, when the ASGI server supports lifespans.

    Args:
        urlpatterns: List in ``urls.py``, or another one for ``include()`` to serve everything under a prefix.
            As always in Django, a pattern before these wins.
        server: Server with everything registered.
        subscriptions: Only for ``XrpcServer``. ``skip`` confirms that subscriptions are served separately,
            by :meth:`XrpcServer.serve_subscriptions`.

    Raises:
        :class:`RuntimeError`: The patterns already have a server, or subscriptions are registered and not skipped.
    """
    if any(str(pattern.pattern) == _XRPC_PATTERN for pattern in urlpatterns):
        raise already_mounted()

    if isinstance(server, AsyncXrpcServer):
        create_view = functools.partial(_create_async_view, start=server.startup)
    else:
        check_subscriptions(server, subscriptions)
        create_view = functools.partial(_create_sync_view, start=wsgi.WsgiLifespan(server).start)

    urlpatterns.append(re_path(_XRPC_PATTERN, create_view(server.handle)))
    _add_http_routes(urlpatterns, server, create_view)


def mount_oauth(urlpatterns: t.List[t.Any], login: 't.Union[OAuthWebFlow, AsyncOAuthWebFlow]') -> None:
    """Add the routes of a login to URL patterns, with or without :func:`mount_xrpc`.

    CSRF protection skips these views, as the login itself checks where a request comes from.
    ``LoginRequiredMiddleware`` skips them too, and ``ATOMIC_REQUESTS`` works as in :func:`mount_xrpc`.

    Args:
        urlpatterns: List in ``urls.py``, or another one for ``include()`` to serve everything under a prefix.
        login: Login with everything configured. ``AsyncOAuthWebFlow`` is for projects under ASGI.
    """
    is_async = iscoroutinefunction(login.handle_http_route)
    _add_http_routes(urlpatterns, login, _create_async_view if is_async else _create_sync_view)


def wrap_asgi_application(
    application: t.Callable[..., t.Awaitable[None]], server: 'AsyncXrpcServer[t.Any]', *, prefix: str = '/xrpc'
) -> _AsgiApplication:
    """Add to an ASGI application what Django does not do: subscriptions, lifespans of the server and body limits.

    It also closes a response in parts when the client leaves before the first one is sent.

    Django stores a whole request body before it calls a view. Behind this wrapper it stores no more than the largest
    limit of the server. Everything outside of the prefix goes to the given application as it is::

        application = wrap_asgi_application(get_asgi_application(), server)

    Args:
        application: Result of ``get_asgi_application()``, or a router of Channels around it.
        server: Server that is also given to :func:`mount_xrpc`.
        prefix: Path in front of NSIDs, together with the prefix of ``include()``.
    """
    prefix = prefix.rstrip('/')
    xrpc_application = server.asgi(prefix=prefix)
    limits = [server.limits, *(route.limits for route in server.routes.values() if route.limits)]
    max_body_size = max(max(limit.json_body, limit.raw_body) for limit in limits)

    async def wrapped(scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] == 'lifespan':
            await xrpc_application(scope, receive, send)
            return

        is_xrpc = get_nsid(get_path(scope), prefix) is not None
        if scope['type'] == 'websocket':
            await (xrpc_application if is_xrpc else application)(scope, receive, send)
            return

        receive = _LimitedBody(receive, max_body_size).receive if is_xrpc else receive
        bodies: t.List[_AsyncBody] = []
        try:
            await application({**scope, _BODIES_KEY: bodies}, receive, send)
        finally:
            for body in bodies:
                await body.aclose()

    return wrapped


def get_request(ctx: 'Context[t.Any]') -> HttpRequest:
    """Get the request that a query or a procedure serves. Its body belongs to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method, or it is a subscription.
    """
    return get_raw_request(ctx, HttpRequest)


class _LimitedBody:
    """Ends a request body right after it becomes too large, so that the server sees that and refuses it."""

    def __init__(self, receive: Receive, max_size: int) -> None:
        self._receive = receive
        self._size_left = max_size
        self._is_received = False

    async def receive(self) -> Message:
        while True:
            message = await self._receive()
            if message['type'] != 'http.request':
                return message
            if self._is_received:
                # middleware repeats the body, and Django takes a second one for a mistake
                await asyncio.Event().wait()

            self._is_received = not message.get('more_body', False)
            if self._size_left >= 0:
                self._size_left -= len(message.get('body', b''))
                return {**message, 'more_body': self._size_left >= 0 and not self._is_received}


class _ViewDecorator(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, view: t.Callable[te.Concatenate[_RequestT, _CredentialsT_co, _P], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[te.Concatenate[_RequestT, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResponseT, HttpResponse]]]: ...

    @t.overload
    def __call__(
        self, view: t.Callable[te.Concatenate[_RequestT, _CredentialsT_co, _P], _ResponseT], /
    ) -> t.Callable[te.Concatenate[_RequestT, _P], t.Union[_ResponseT, HttpResponse]]: ...


class _AsyncViewDecorator(te.Protocol[_CredentialsT_co]):
    def __call__(
        self, view: t.Callable[te.Concatenate[_RequestT, _CredentialsT_co, _P], t.Awaitable[_ResponseT]], /
    ) -> t.Callable[te.Concatenate[_RequestT, _P], t.Coroutine[t.Any, t.Any, t.Union[_ResponseT, HttpResponse]]]: ...


@t.overload
def require_auth(auth: Auth[_CredentialsT], *, lxm: str = '') -> _ViewDecorator[_CredentialsT]: ...


@t.overload
def require_auth(auth: AsyncAuth[_CredentialsT], *, lxm: str = '') -> _AsyncViewDecorator[_CredentialsT]: ...


def require_auth(auth: AnyAuth[t.Any], *, lxm: str = '') -> t.Any:
    """Authenticate callers of an ordinary view. The view gets the credentials after the request.

    A class-based view takes it as ``@method_decorator(require_auth(auth), name='dispatch')``, or on its methods as
    ``@method_decorator(require_auth(auth))``.

    Args:
        auth: Kind of authentication. An asynchronous one needs an asynchronous view.
        lxm: Method that a service token must be issued for.

    Raises:
        :class:`TypeError`: The authentication needs an asynchronous view, or a method is not wrapped as above.
    """

    def decorator(view: _View) -> _View:
        # `method_decorator` first tries a decorator on a function of its own
        if view.__module__ == method_decorator.__module__:
            return view

        _check_first_argument(view)
        if _is_async_view(view):
            return _guard_async_view(view, auth, lxm)
        if isinstance(auth, AsyncAuth):
            raise TypeError(f'{type(auth).__name__} needs an asynchronous view')

        return _guard_view(view, auth, lxm)

    return decorator


def _check_first_argument(view: _View) -> None:
    if next(iter(inspect.signature(view, follow_wrapped=False).parameters), '') == 'self':
        raise TypeError('Method of a class needs @method_decorator(require_auth(auth))')


def _is_async_view(view: _View) -> bool:
    """Tell whether a view gives a coroutine. ``dispatch`` of an asynchronous class does, being an ordinary method."""
    # before Python 3.10 a partial of a method is not recognized
    function = view.func if isinstance(view, functools.partial) else view
    if iscoroutinefunction(view) or iscoroutinefunction(function):
        return True

    current: t.Any = view
    while current is not None:
        method = current.func if isinstance(current, functools.partial) else current
        if getattr(getattr(method, '__self__', None), 'view_is_async', False):
            return True
        current = getattr(current, '__wrapped__', None)

    return False


def _guard_view(view: _View, auth: Auth[t.Any], lxm: str) -> _View:
    @functools.wraps(view)
    def wrapper(request: HttpRequest, *args: t.Any, **kwargs: t.Any) -> t.Any:
        xrpc_request = build_request(request)
        try:
            credentials = authenticate_route(auth, xrpc_request, lxm)
        except XrpcServerError as e:
            return to_response(xrpc_request, refuse_route(e))

        return view(request, credentials, *args, **kwargs)

    return wrapper


def _guard_async_view(view: _View, auth: AnyAuth[t.Any], lxm: str) -> _View:
    @functools.wraps(view)
    async def wrapper(request: HttpRequest, *args: t.Any, **kwargs: t.Any) -> t.Any:
        xrpc_request = build_request(request)
        try:
            credentials = await authenticate_route_async(auth, xrpc_request, lxm)
        except XrpcServerError as e:
            return to_response(xrpc_request, refuse_route(e))

        return await view(request, credentials, *args, **kwargs)

    return wrapper


def _add_http_routes(
    urlpatterns: t.List[t.Any],
    server: 't.Union[XrpcServer[t.Any], AsyncXrpcServer[t.Any], OAuthWebFlow, AsyncOAuthWebFlow]',
    create_view: t.Callable[[_Respond], _View],
) -> None:
    for path in server.http_routes:
        view = create_view(functools.partial(server.handle_http_route, path))
        urlpatterns.append(re_path(rf'^{re.escape(path.lstrip("/"))}\Z', view))


def _create_sync_view(respond: _Respond, start: t.Optional[t.Callable[[], None]] = None) -> _View:
    def view(request: HttpRequest, nsid: str = '') -> HttpResponseBase:
        if start is not None:
            start()

        xrpc_request = build_request(request, nsid.rstrip('/'))
        response = respond(xrpc_request)
        if response.status >= HTTPStatus.BAD_REQUEST:
            _roll_back_atomic_requests()

        return to_response(xrpc_request, response)

    return _exempt_view(view)


def _create_async_view(respond: _Respond, start: t.Optional[t.Callable[[], t.Awaitable[None]]] = None) -> _View:
    async def view(request: HttpRequest, nsid: str = '') -> HttpResponseBase:
        if start is not None:
            await start()

        xrpc_request = build_request(request, nsid.rstrip('/'), is_async=True)
        response = await respond(xrpc_request)
        return to_response(xrpc_request, response)

    for alias in connections:
        transaction.non_atomic_requests(alias)(view)

    return _exempt_view(view)


def _exempt_view(view: _View) -> _View:
    vars(view).update(csrf_exempt=True, login_required=False)
    return view


def _roll_back_atomic_requests() -> None:
    for connection in connections.all():
        if connection.settings_dict['ATOMIC_REQUESTS'] and connection.in_atomic_block:
            connection.set_rollback(True)


def build_request(request: HttpRequest, nsid: str = '', *, is_async: bool = False) -> XrpcRequest:
    """Create the neutral request from a request of Django."""
    return XrpcRequest(
        method=request.method or '',
        nsid=nsid,
        headers=((name, value) for name, value in request.headers.items() if value),
        read_chunk=_create_async_reader(request) if is_async else _create_reader(request),
        query=request.META.get('QUERY_STRING', ''),
        url=request.build_absolute_uri(),
        client=request.META.get('REMOTE_ADDR') or None,
        raw=request,
    )


def _create_reader(request: HttpRequest) -> ReadChunk:
    # Django takes a chunked body under WSGI for an empty one
    if isinstance(request, WSGIRequest) and 'HTTP_TRANSFER_ENCODING' in request.META:
        return t.cast('ReadChunk', wsgi.build_request(request.environ, '').read_chunk)

    # a body that the application has taken from `request.body` is kept, and one that it has parsed or read is not
    is_kept = hasattr(request, '_body')
    is_consumed = not is_kept and getattr(request, '_read_started', False) and wsgi.has_body(request.META)
    body = io.BytesIO(request.body) if is_kept else request

    def read_chunk() -> bytes:
        if is_consumed:
            raise body_already_read()

        try:
            return body.read(BODY_CHUNK_SIZE)
        except OSError:
            raise client_disconnected() from None

    return read_chunk


def _create_async_reader(request: HttpRequest) -> AsyncReadChunk:
    read = _create_reader(request)

    async def read_chunk() -> bytes:
        return read()

    return read_chunk


class _RepeatedHeaders(HttpResponseBase):
    """Response that may have several headers of the same name, which Django allows only for cookies."""

    _repeated_headers: t.Sequence[t.Tuple[str, str]] = ()

    def set_headers(self, headers: t.Iterable[t.Tuple[str, str]]) -> None:
        del self.headers['Content-Type']

        repeated = []
        for name, value in headers:
            if name in self.headers:
                repeated.append((name, value))
            else:
                self.headers[name] = value
        self._repeated_headers = repeated

    @te.override
    def items(self) -> t.Any:
        return [*self.headers.items(), *self._repeated_headers]


class _Response(_RepeatedHeaders, HttpResponse):
    pass


class _StreamingResponse(_RepeatedHeaders, StreamingHttpResponse):
    pass


def to_response(xrpc_request: XrpcRequest, response: XrpcResponse) -> HttpResponse:
    """Convert a response to that of Django."""
    converted: t.Any
    if isinstance(response.body, bytes):
        converted = _Response(response.body, status=response.status)
    else:
        converted = _StreamingResponse(_iterate(xrpc_request, response), status=response.status)

    is_wsgi = isinstance(xrpc_request.raw, WSGIRequest)
    converted.set_headers(wsgi.get_headers(response) if is_wsgi else response.headers.multi_items())
    return t.cast('HttpResponse', converted)


def _iterate(xrpc_request: XrpcRequest, response: XrpcResponse) -> t.Union[t.Iterator[bytes], t.AsyncIterable[bytes]]:
    is_async = isinstance(xrpc_request.raw, ASGIRequest) or isinstance(response.body, abc.AsyncIterable)
    if is_async:
        body = _AsyncBody(xrpc_request, response.aiter_body())
        getattr(xrpc_request.raw, 'scope', {}).get(_BODIES_KEY, []).append(body)
        return body

    return wsgi.WsgiBody(xrpc_request, response.iter_body())


class _AsyncBody(t.AsyncIterable[bytes]):
    """Response body in parts, which Django can also close before it asks for the first one."""

    def __init__(self, xrpc_request: XrpcRequest, stream: AsyncResponseStream) -> None:
        self._request = xrpc_request
        self._stream = stream
        self._is_finished = False

    @te.override
    async def __aiter__(self) -> t.AsyncGenerator[bytes, None]:
        try:
            async for chunk in self._stream:
                yield chunk
            self._is_finished = True
        finally:
            await self.aclose()

    def close(self) -> None:
        """Stop the source of the body. Django calls it in a thread at the end of a request."""
        async_to_sync(self.aclose)()

    async def aclose(self) -> None:
        """Do the same in the event loop."""
        self._request.cancelled = not self._is_finished
        await self._stream.close()
