"""Parts that adapters share."""

import functools
import inspect
import typing as t
from http import HTTPStatus

import typing_extensions as te
from atproto_core._effects import run_flow, run_flow_async

from atproto_server._calls import is_async_callable
from atproto_server._pipeline import build_error_response, logger
from atproto_server.auth.base import AnyAuth, Auth, authenticate_flow
from atproto_server.exceptions import InvalidRequestError, NotFoundError, XrpcServerError
from atproto_server.http import XrpcRequest, XrpcResponse

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.context import Context
    from atproto_server.server import XrpcServer

BODY_CHUNK_SIZE: t.Final = 64 * 1024
HEARTBEAT_INTERVAL: t.Final = 20.0
MAX_MESSAGE_SIZE: t.Final = 64 * 1024
STATUS_CLIENT_CLOSED_REQUEST: t.Final = 499

_POSITIONAL_KINDS: t.Final = (
    inspect.Parameter.POSITIONAL_ONLY,
    inspect.Parameter.POSITIONAL_OR_KEYWORD,
    inspect.Parameter.VAR_POSITIONAL,
)

_CredentialsT = t.TypeVar('_CredentialsT')
_RequestT = t.TypeVar('_RequestT')

#: For frameworks that register a route for every HTTP method.
HTTP_METHODS: t.Final = ('GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS')

SubscriptionsMode: te.TypeAlias = te.Literal['raise', 'skip']


class HttpRoutes(t.Protocol):
    """Source of HTTP routes for a synchronous framework, such as a server or a login."""

    @property
    def http_routes(self) -> t.Mapping[str, t.Callable[[XrpcRequest], t.Any]]:
        """Handlers by exact path."""

    def handle_http_route(self, path: str, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to one of the paths."""


class AsyncHttpRoutes(t.Protocol):
    """Source of HTTP routes for an asynchronous framework. See :class:`HttpRoutes`."""

    @property
    def http_routes(self) -> t.Mapping[str, t.Callable[[XrpcRequest], t.Any]]:
        """Handlers by exact path."""

    async def handle_http_route(self, path: str, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to one of the paths."""


def get_nsid(path: str, prefix: str) -> t.Optional[str]:
    """Get the last segment of an XRPC path below the mount point.

    Args:
        path: Unquoted path.
        prefix: Path in front of NSIDs, such as ``/xrpc``.

    Returns:
        :obj:`str`: NSID as the client sent it, or :obj:`None` when the path is outside of XRPC.
    """
    start = f'{prefix}/'
    return path[len(start) :].rstrip('/') if path.startswith(start) else None


async def read_nothing() -> bytes:
    """Read the body of a request that has none, or whose body belongs to the application."""
    return b''


def not_found(method: str = 'GET') -> XrpcResponse:
    """Get the response for a path outside of XRPC.

    Args:
        method: HTTP method of the request.
    """
    response = build_error_response(NotFoundError())
    if method == 'HEAD':
        response.body = b''

    return response


def client_disconnected() -> InvalidRequestError:
    """Get the error for a request body that ends because the client is gone."""
    return InvalidRequestError('Client disconnected before the end of the request body')


def body_already_read() -> RuntimeError:
    """Get the error for a request body that the application has read without keeping it."""
    return RuntimeError('The application has read the request body before the server')


def check_subscriptions(server: 'XrpcServer[t.Any]', mode: SubscriptionsMode) -> None:
    """Check that nobody expects subscriptions from a framework without WebSocket.

    Raises:
        :class:`RuntimeError`: Subscriptions are registered and not skipped.
    """
    if mode == 'raise' and server.has_subscriptions:
        raise RuntimeError(
            "WSGI has no WebSocket. Pass subscriptions='skip' and serve them with server.serve_subscriptions()"
        )


def missing_framework(package: str) -> ModuleNotFoundError:
    """Get the error for an adapter whose framework is not installed."""
    return ModuleNotFoundError(f'This module needs {package}. Run: pip install {package}')


def already_mounted() -> RuntimeError:
    """Get the error for a second server at the same place, which would hide one of the two."""
    return RuntimeError('The application already has a server at /xrpc. Register all methods in one server')


def shut_down_after_failure(
    start: t.Callable[[], t.Awaitable[None]], server: 'AsyncXrpcServer[t.Any]'
) -> t.Callable[[], t.Awaitable[None]]:
    """Make the start of an application stop the server when a later hook of the application fails."""

    @functools.wraps(start)
    async def start_or_shut_down() -> None:
        try:
            await start()
        except BaseException:
            await server.shutdown()
            raise

    return start_or_shut_down


def check_async_handler(handler: t.Callable[..., t.Any]) -> None:
    """Check the handler of an ordinary route in an asynchronous framework.

    Raises:
        :class:`TypeError`: The handler is not asynchronous.
    """
    if not is_async_callable(handler):
        raise TypeError('Handler must be asynchronous')


def check_view(view: t.Callable[..., t.Any]) -> None:
    """Check that a view can take credentials as a positional argument.

    Raises:
        :class:`TypeError`: It cannot, like what ``as_view()`` of a class makes.
    """
    parameters = inspect.signature(view, follow_wrapped=False).parameters.values()
    if not any(parameter.kind in _POSITIONAL_KINDS for parameter in parameters):
        raise TypeError('View has no argument for the credentials. In a class, decorate its methods')


def get_raw_request(ctx: 'Context[t.Any]', request_type: t.Type[_RequestT]) -> _RequestT:
    """Get the request of a framework that a method serves.

    Raises:
        :class:`TypeError`: The method is served by another framework, or over another protocol.
    """
    request = ctx.request.raw
    if not isinstance(request, request_type):
        raise TypeError(f'Expected {request_type.__name__}, but the method is served with {type(request).__name__}')

    return request


def authenticate_route(auth: Auth[_CredentialsT], request: XrpcRequest, lxm: str) -> _CredentialsT:
    """Authenticate the caller of an ordinary route.

    Args:
        auth: Kind of authentication.
        request: Request converted by the adapter. Its NSID and body are not used.
        lxm: Method that a service token must be issued for. Other kinds of authentication ignore it.

    Raises:
        :class:`XrpcServerError`: The caller is refused. :func:`refuse_route` makes a response of it.
    """
    return run_flow(authenticate_flow(auth, request, lxm, None))


async def authenticate_route_async(auth: AnyAuth[_CredentialsT], request: XrpcRequest, lxm: str) -> _CredentialsT:
    """Authenticate the caller of an ordinary route. See :func:`authenticate_route`."""
    return await run_flow_async(authenticate_flow(auth, request, lxm, None))


def refuse_route(error: XrpcServerError) -> XrpcResponse:
    """Get the response of an ordinary route that refuses its caller. The body is always :obj:`bytes`."""
    if error.status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        logger.error('Failed to authenticate a request', exc_info=error)

    return build_error_response(error)
