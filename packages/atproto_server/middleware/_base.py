"""Middleware that is written as flows, so one object serves both servers."""

import abc
import logging
import time
import typing as t
from dataclasses import dataclass

import typing_extensions as te
from atproto_core._effects import Flow

from atproto_server.context import get_original_failure, set_failure
from atproto_server.exceptions import XrpcServerError
from atproto_server.http import Headers, XrpcRequest, XrpcResponse

if t.TYPE_CHECKING:
    from atproto_server.context import Context

logger = logging.getLogger('atproto_server')

#: Name of every method that the server does not have.
UNKNOWN_METHOD: t.Final = '_unknown'
#: Name of every method that is passed to another service.
PROXIED_METHOD: t.Final = '_proxied'

# the status that access logs use for a client that is gone
_CLIENT_CLOSED_REQUEST: t.Final = 499

NextCall = t.Callable[['Context[t.Any]'], Flow[XrpcResponse]]
NextAnswer = t.Callable[[], Flow[XrpcResponse]]


class CallMiddleware(abc.ABC):
    """Middleware around calls of methods. A server, a router and a single method take it."""

    #: Whether it runs once the caller is authenticated.
    is_after_auth: bool = False

    @property
    def needs_async(self) -> bool:
        """Whether only ``AsyncXrpcServer`` can run it."""
        return False

    @abc.abstractmethod
    def call_flow(self, ctx: 'Context[t.Any]', call_next: NextCall) -> Flow[XrpcResponse]:
        """Serve one call. Failures of the method are :class:`XrpcServerError`."""


@dataclass
class Exchange:
    """Request while it is served.

    Attributes:
        request: The request.
        name: Registered NSID or path, or one of a few names for everything else. Clients cannot make up new ones.
        ctx: Context of the call, once the method is found.
    """

    request: XrpcRequest
    name: str
    ctx: 't.Optional[Context[t.Any]]' = None


class RequestMiddleware(abc.ABC):
    """Middleware around everything that the server answers, errors and extra HTTP routes included.

    Only a server takes it, and it is always outside of :class:`CallMiddleware`.
    """

    #: Whether it answers ``OPTIONS`` requests.
    answers_options: t.ClassVar[bool] = False

    @abc.abstractmethod
    def request_flow(self, exchange: Exchange, call_next: NextAnswer) -> Flow[XrpcResponse]:
        """Serve one request. An accepted subscription has the status 101."""


class Observer(RequestMiddleware, abc.ABC):
    """Learns the outcome of every request. Its own failures do not affect the response."""

    @abc.abstractmethod
    def _observe(self, exchange: Exchange, status: int, duration: float) -> None: ...

    @te.override
    def request_flow(self, exchange: Exchange, call_next: NextAnswer) -> Flow[XrpcResponse]:
        started_at = time.perf_counter()
        status = _CLIENT_CLOSED_REQUEST
        try:
            response = yield from call_next()
            status = response.status
            return response
        finally:
            try:
                self._observe(exchange, status, time.perf_counter() - started_at)
            except Exception:
                logger.exception('%s failed', type(self).__name__)


def get_caller_did(ctx: 't.Optional[Context[t.Any]]') -> t.Optional[str]:
    """Get the DID of an authenticated caller, if its credentials have one."""
    did = getattr(ctx.auth, 'did', None) if ctx is not None else None
    return did if isinstance(did, str) else None


def copy_error(ctx: 'Context[t.Any]', error: XrpcServerError) -> XrpcServerError:
    """Copy a raised error to add headers to it, as an application may raise the same object every time."""
    copied = type(error).__new__(type(error), *error.args)
    copied.__dict__.update(error.__dict__, headers=dict(error.headers))
    # the log shows what led to the error, and not the error twice
    copied.__cause__ = error.__cause__ if error.__suppress_context__ else error.__context__
    set_failure(ctx, copied, get_original_failure(ctx, error))
    return copied.with_traceback(error.__traceback__)


def add_vary(headers: Headers, names: t.Iterable[str]) -> None:
    """Add names of request headers that the response depends on."""
    present = [name.strip() for name in headers.get('vary', '').split(',') if name.strip()]
    known = {name.lower() for name in present}
    if '*' in known:
        return

    headers['vary'] = ', '.join([*present, *(name for name in names if name.lower() not in known)])
