"""Registered methods and how they are found."""

import inspect
import typing as t
from dataclasses import dataclass, replace

import typing_extensions as te
from atproto_core.nsid import validate_nsid
from atproto_lexicon.method import Procedure, Query, Subscription

from atproto_server._lexicon import RuntimeMethod
from atproto_server.exceptions import InvalidRequestError, MethodNotImplementedError
from atproto_server.http import READ_METHODS
from atproto_server.middleware._base import CallMiddleware
from atproto_server.params import ParamsParser

if t.TYPE_CHECKING:
    from atproto_server.auth.base import AsyncAuth, Auth
    from atproto_server.context import Context

DEFAULT_MAX_JSON_BODY: t.Final = 1024 * 1024
DEFAULT_MAX_RAW_BODY: t.Final = 50 * 1024 * 1024
DEFAULT_MAX_JSON_DEPTH: t.Final = 64
DEFAULT_MAX_JSON_VALUES: t.Final = 50_000
DEFAULT_MAX_QUERY_LENGTH: t.Final = 64 * 1024
DEFAULT_BODY_TIMEOUT: t.Final = 300.0
DEFAULT_MAX_STREAM_BUFFER: t.Final = 1024 * 1024
DEFAULT_STREAM_TIMEOUT: t.Final = 30.0

HEALTH_NSID: t.Final = '_health'
SUBPROTOCOL_CBOR: t.Final = 'xrpc.v0.cbor'
SUBPROTOCOL_JSON: t.Final = 'xrpc.v1.json'
SUPPORTED_SUBPROTOCOLS: t.Final = (SUBPROTOCOL_CBOR, SUBPROTOCOL_JSON)

PROXY_HEADER: t.Final = 'atproto-proxy'

Method: te.TypeAlias = t.Union[Query[t.Any, t.Any], Procedure[t.Any, t.Any, t.Any], Subscription[t.Any, t.Any]]
Handler: te.TypeAlias = t.Callable[..., t.Any]
AnyAuth: te.TypeAlias = t.Union['Auth[t.Any]', 'AsyncAuth[t.Any]']


@dataclass(frozen=True)
class Limits:
    """What one request may use.

    Attributes:
        json_body: Size of a JSON body in bytes.
        raw_body: Size of any other body in bytes.
        json_depth: Nesting of arrays and objects in a JSON body.
        json_values: Number of values in a JSON body, arrays and objects included.
        query_length: Length of the query string.
        body_timeout: Seconds that the server waits for a body in total. A synchronous server checks it between reads,
            so a client that sends nothing is dropped by the socket timeout of the WSGI server.
        handler_timeout: Seconds that a handler may take before the client gets 504. No limit by default. An
            asynchronous handler is cancelled. A synchronous one cannot be interrupted: it should check
            ``ctx.cancelled``, which becomes true. Until it returns it keeps its thread, and an asynchronous server
            has a limited number of them. Reading a body with ``stream=True`` counts, and sending a streamed
            response does not.
        stream_buffer: Bytes of messages waiting to be sent to one subscriber.
        stream_timeout: Seconds that a full buffer may take to make room before the subscriber is dropped.
    """

    json_body: int = DEFAULT_MAX_JSON_BODY
    raw_body: int = DEFAULT_MAX_RAW_BODY
    json_depth: int = DEFAULT_MAX_JSON_DEPTH
    json_values: int = DEFAULT_MAX_JSON_VALUES
    query_length: int = DEFAULT_MAX_QUERY_LENGTH
    body_timeout: float = DEFAULT_BODY_TIMEOUT
    handler_timeout: t.Optional[float] = None
    stream_buffer: int = DEFAULT_MAX_STREAM_BUFFER
    stream_timeout: float = DEFAULT_STREAM_TIMEOUT


class MiddlewareFunction(t.Protocol):
    """Middleware function of either server."""

    def __call__(self, ctx: 'Context[t.Any]', call_next: t.Any, /) -> t.Any: ...


AnyMiddleware: te.TypeAlias = t.Union[MiddlewareFunction, CallMiddleware]


@dataclass(frozen=True)
class Route:
    """Method with everything needed to serve it."""

    method: Method
    handler: Handler
    is_async: bool
    auth: AnyAuth
    params: t.Union[ParamsParser, RuntimeMethod]
    limits: t.Optional[Limits] = None
    middleware: t.Tuple[AnyMiddleware, ...] = ()
    is_streamed: bool = False
    runtime: t.Optional[RuntimeMethod] = None

    @property
    def http_methods(self) -> t.Tuple[str, ...]:
        """HTTP methods that the kind of the method allows."""
        return ('POST',) if isinstance(self.method, Procedure) else READ_METHODS

    @property
    def is_subscription(self) -> bool:
        return isinstance(self.method, Subscription)

    def with_outer_middleware(self, middleware: t.Sequence[AnyMiddleware]) -> 'Route':
        return replace(self, middleware=(*middleware, *self.middleware))


def normalize_nsid(nsid: str) -> str:
    """Convert the domain part, which is case-insensitive, to lower case."""
    domain, _, name = nsid.rpartition('.')
    return f'{domain.lower()}.{name}'


def find_route(routes: t.Mapping[str, Route], nsid: str) -> Route:
    """Find the method that a request calls.

    Raises:
        :class:`InvalidRequestError`: The path does not end with an NSID.
        :class:`MethodNotImplementedError`: The method is not registered.
    """
    if not validate_nsid(nsid, soft_fail=True):
        raise InvalidRequestError('Invalid NSID in the path')

    nsid = normalize_nsid(nsid)
    route = routes.get(nsid)
    if route is None:
        raise MethodNotImplementedError(f'Method {nsid} is not implemented on this server')

    return route


def get_method(module: object) -> Method:
    """Get the descriptor out of a lexicon module.

    Raises:
        :class:`TypeError`: The module does not describe a method.
    """
    method = getattr(module, 'Main', None)
    if not isinstance(method, (Query, Procedure, Subscription)):
        raise TypeError(f'{getattr(module, "__name__", module)!r} is not a lexicon module of a method')
    if isinstance(method, Subscription) and get_subprotocol(method) not in SUPPORTED_SUBPROTOCOLS:
        raise TypeError(f'{method.nsid} uses {method.subprotocol}, which is not supported')

    return method


def get_subprotocol(method: Subscription[t.Any, t.Any]) -> str:
    """Get the framing of a client that does not ask for another one."""
    return method.subprotocol or SUBPROTOCOL_CBOR


def check_handler_arguments(method: Method, handler: Handler) -> None:
    """Check that the handler takes what the method gives.

    Raises:
        :class:`TypeError`: The handler has other arguments.
    """
    expected = ['ctx']
    if isinstance(method, Procedure) and method.input_ref is not None:
        expected.insert(0, 'data')
    if method.params is not None:
        expected.insert(0, 'params')

    try:
        signature = inspect.signature(handler)
    except ValueError:
        return

    try:
        signature.bind(*expected)
    except TypeError:
        raise TypeError(f'Handler of {method.nsid} must take ({", ".join(expected)})') from None
