"""Access from web pages of other origins."""

import re
import typing as t
from http import HTTPStatus
from urllib.parse import urlsplit

import typing_extensions as te
from atproto_core._effects import Flow

from atproto_server.http import Headers, XrpcRequest, XrpcResponse
from atproto_server.middleware._base import Exchange, NextAnswer, RequestMiddleware, add_vary

_ANY_ORIGIN: t.Final = '*'
_METHODS: t.Final = 'GET, HEAD, POST'
_HEADER_NAMES_REGEX: t.Final = re.compile(r"[!#$%&'*+\-.^_`|~0-9A-Za-z, ]{1,4096}")

DEFAULT_MAX_AGE: t.Final = 24 * 60 * 60
DEFAULT_EXPOSED_HEADERS: t.Final = (
    'RateLimit-Limit',
    'RateLimit-Remaining',
    'RateLimit-Reset',
    'RateLimit-Policy',
    'Retry-After',
    'DPoP-Nonce',
    'WWW-Authenticate',
    'ETag',
    'X-Request-Id',
    'atproto-repo-rev',
    'atproto-content-labelers',
)


class CORS(RequestMiddleware):
    """Lets web pages of other origins call the server, and answers preflight requests.

    Args:
        origins: ``*`` for every origin, or a collection such as ``['https://app.example.com']``.
        credentials: Whether browsers may send cookies. Needs a list of origins. ``Authorization`` works without it.
        expose: Response headers that pages may read, besides those of the protocol.
        max_age: Seconds that a browser remembers the answer to a preflight request.

    Raises:
        :class:`ValueError`: An origin is malformed, or credentials are allowed for every origin.
    """

    answers_options = True

    def __init__(
        self,
        origins: t.Union[te.Literal['*'], t.Collection[str]] = '*',
        *,
        credentials: bool = False,
        expose: t.Sequence[str] = (),
        max_age: int = DEFAULT_MAX_AGE,
    ) -> None:
        self._is_open = origins == _ANY_ORIGIN
        if isinstance(origins, str) and not self._is_open:
            raise TypeError('Origins must be a collection of strings, or "*"')
        if self._is_open and credentials:
            raise ValueError('Credentials need a list of origins, as any page could act for its visitor')

        self._origins = frozenset() if self._is_open else frozenset(map(_check_origin, origins))
        self._credentials = credentials
        self._exposed_headers = ', '.join([*DEFAULT_EXPOSED_HEADERS, *expose])
        self._max_age = max_age

    @te.override
    def request_flow(self, exchange: Exchange, call_next: NextAnswer) -> Flow[XrpcResponse]:
        request = exchange.request
        if _is_preflight(request):
            return self._answer_preflight(request)

        response = yield from call_next()
        self._add_origin(response.headers, request)
        if 'access-control-allow-origin' in response.headers:
            response.headers['access-control-expose-headers'] = self._exposed_headers

        return response

    def _answer_preflight(self, request: XrpcRequest) -> XrpcResponse:
        response = XrpcResponse(HTTPStatus.NO_CONTENT)
        headers = response.headers
        self._add_origin(headers, request)
        add_vary(headers, ['Access-Control-Request-Headers'])
        if 'access-control-allow-origin' not in headers:
            return response

        headers['access-control-allow-methods'] = _METHODS
        headers['access-control-max-age'] = str(self._max_age)

        requested = request.headers.get('access-control-request-headers', '')
        if _HEADER_NAMES_REGEX.fullmatch(requested):
            headers['access-control-allow-headers'] = requested

        return response

    def _add_origin(self, headers: Headers, request: XrpcRequest) -> None:
        if self._is_open:
            headers['access-control-allow-origin'] = _ANY_ORIGIN
            return

        add_vary(headers, ['Origin'])
        origin = request.headers.get('origin')
        if origin not in self._origins:
            return

        headers['access-control-allow-origin'] = origin
        if self._credentials:
            headers['access-control-allow-credentials'] = 'true'


def _check_origin(origin: str) -> str:
    parts = urlsplit(origin)
    if not parts.scheme or not parts.netloc or origin != f'{parts.scheme}://{parts.netloc}'.lower():
        raise ValueError(f'Origin must look like https://example.com, not {origin!r}')

    return origin


def _is_preflight(request: XrpcRequest) -> bool:
    return (
        request.method == 'OPTIONS'
        and 'origin' in request.headers
        and 'access-control-request-method' in request.headers
    )
