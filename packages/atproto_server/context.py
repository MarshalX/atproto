"""What a handler knows about the request it serves."""

import re
import time
import typing as t
from dataclasses import dataclass

import typing_extensions as te
from atproto_core.uri.space import is_did

from atproto_server.exceptions import InvalidRequestError
from atproto_server.http import Headers, XrpcRequest

if t.TYPE_CHECKING:
    from atproto_server.routing import Method

AuthT_co = te.TypeVar('AuthT_co', covariant=True, default=None)

_ACCEPT_LABELERS_HEADER: t.Final = 'atproto-accept-labelers'
_REDACT_PARAMETER_REGEX: t.Final = re.compile(r'redact(=\?1)?')


@dataclass(frozen=True)
class AcceptedLabeler:
    """Labeler that the client asks for.

    Attributes:
        did: DID of the labeler.
        redact: Whether content that the labeler takes down must be removed from the response.
    """

    did: str
    redact: bool = False


class Context(t.Generic[AuthT_co]):
    """Context of one call. It is not shared between requests.

    Args:
        method: Descriptor of the called method.
        request: Request being served.
        auth: Credentials of the caller.
    """

    __slots__ = ('_auth', '_deadline', '_failure', '_labelers', 'method', 'request', 'response_headers', 'state')

    def __init__(self, method: 'Method', request: XrpcRequest, auth: AuthT_co) -> None:
        self.method = method
        self.request = request
        #: Headers to add to a successful response.
        self.response_headers = Headers()
        #: Values that middleware leaves for the handler.
        self.state: t.Dict[str, t.Any] = {}
        self._auth = auth
        self._deadline: t.Optional[float] = None
        self._failure: t.Optional[t.Tuple[Exception, Exception]] = None
        self._labelers: t.Optional[t.Tuple[AcceptedLabeler, ...]] = None

    @property
    def auth(self) -> AuthT_co:
        """Credentials of the caller. Middleware sees them after the call."""
        return self._auth

    @property
    def cancelled(self) -> bool:
        """Whether nobody waits for the answer: the client is gone, or ``Limits.handler_timeout`` is over.

        A long synchronous handler should check it.
        """
        return self.request.cancelled or is_late(self)

    @property
    def labelers(self) -> t.Optional[t.Tuple[AcceptedLabeler, ...]]:
        """Labelers from ``atproto-accept-labelers``, or :obj:`None` when the client leaves the choice to the server.

        Raises:
            :class:`InvalidRequestError`: The header is malformed.
        """
        header = self.request.headers.get(_ACCEPT_LABELERS_HEADER)
        if header is None:
            return None

        if self._labelers is None:
            self._labelers = _parse_labelers(header)

        return self._labelers

    @te.override
    def __repr__(self) -> str:
        return f'Context({self.method.nsid})'


def set_auth(ctx: Context[object], auth: object) -> None:
    """Store the credentials once they are checked."""
    ctx._auth = auth


def set_failure(ctx: Context[object], answer: Exception, original: Exception) -> None:
    """Remember which exception an error stands for."""
    ctx._failure = (answer, original)


def get_original_failure(ctx: Context[object], error: Exception) -> Exception:
    """Get the exception that an error stands for, or the error itself."""
    if ctx._failure is None or ctx._failure[0] is not error:
        return error

    return ctx._failure[1]


def is_late(ctx: Context[object]) -> bool:
    """Tell whether the time of the handler is over."""
    return ctx._deadline is not None and time.monotonic() >= ctx._deadline


def set_deadline(ctx: Context[object], timeout: t.Optional[float]) -> None:
    """Start the time that the handler has, or stop it with :obj:`None`."""
    ctx._deadline = None if timeout is None else time.monotonic() + timeout


def _parse_labelers(header: str) -> t.Tuple[AcceptedLabeler, ...]:
    redact_by_did: t.Dict[str, bool] = {}

    for item in filter(None, (part.strip() for part in header.split(','))):
        did, *parameters = (part.strip() for part in item.split(';'))
        if not is_did(did):
            raise InvalidRequestError(f'Invalid {_ACCEPT_LABELERS_HEADER} header')

        redact = any(_REDACT_PARAMETER_REGEX.fullmatch(parameter) for parameter in parameters)
        redact_by_did[did] = redact_by_did.get(did, False) or redact

    return tuple(AcceptedLabeler(did, redact) for did, redact in redact_by_did.items())
