"""Caching of query results by browsers and proxies."""

import hashlib
import re
import typing as t
from http import HTTPStatus

import typing_extensions as te
from atproto_core._effects import Flow, call
from atproto_lexicon.method import Query

from atproto_server.exceptions import XrpcServerError
from atproto_server.http import AsyncResponseStream, ResponseStream, XrpcRequest, XrpcResponse
from atproto_server.middleware._base import CallMiddleware, NextCall, add_vary, copy_error

if t.TYPE_CHECKING:
    from atproto_server.context import Context

_ETAG_REGEX: t.Final = re.compile(r'(?:W/)?("[^"]*")')
_CREDENTIAL_HEADERS: t.Final = ('authorization', 'cookie', 'dpop')
_VARY: t.Final = ('Authorization', 'Cookie', 'atproto-accept-labelers', 'atproto-proxy')


class Cache(CallMiddleware):
    """Lets clients and proxies cache successful answers of queries.

    Answers get ``Cache-Control``, ``Vary`` and an ``ETag``, and a client that already has the same answer gets 304.
    The answer to a request with credentials is ``private``. Errors are never cached. ``Cache-Control`` and ``ETag``
    that the handler sets are kept. Streamed answers get no ``ETag`` of their own.

    Args:
        max_age: Seconds that an answer may be reused for. With 0 it is checked with the server every time.
        vary: Names of more request headers that answers depend on, such as ``Accept-Language``.
    """

    def __init__(self, max_age: int, *, vary: t.Sequence[str] = ()) -> None:
        if max_age < 0:
            raise ValueError('Age must not be negative')

        self._max_age = max_age
        self._vary = (*_VARY, *vary)

    @te.override
    def call_flow(self, ctx: 'Context[t.Any]', call_next: NextCall) -> Flow[XrpcResponse]:
        if not isinstance(ctx.method, Query):
            return (yield from call_next(ctx))

        try:
            response = yield from call_next(ctx)
        except XrpcServerError as e:
            error = copy_error(ctx, e)
            error.headers.setdefault('cache-control', 'no-store')
            raise error from error.__cause__

        if response.status != HTTPStatus.OK:
            return response

        self._describe(ctx, response)
        if _is_known(ctx.request, response):
            yield from _drop_body(response)

        return response

    def _describe(self, ctx: 'Context[t.Any]', response: XrpcResponse) -> None:
        headers = response.headers
        add_vary(headers, self._vary)
        if 'cache-control' not in headers:
            scope = 'private' if _is_personal(ctx, response) else 'public'
            headers['cache-control'] = f'{scope}, max-age={self._max_age}'

        if 'etag' not in headers and isinstance(response.body, bytes) and 'no-store' not in headers['cache-control']:
            headers['etag'] = f'W/"{hashlib.sha256(response.body).hexdigest()[:32]}"'


def _is_personal(ctx: 'Context[t.Any]', response: XrpcResponse) -> bool:
    has_credentials = any(name in ctx.request.headers for name in _CREDENTIAL_HEADERS)
    return has_credentials or ctx.auth is not None or 'set-cookie' in response.headers


def _is_known(request: XrpcRequest, response: XrpcResponse) -> bool:
    etag, known = response.headers.get('etag'), request.headers.get('if-none-match')
    if etag is None or known is None:
        return False

    return known.strip() == '*' or etag.removeprefix('W/') in _ETAG_REGEX.findall(known)


def _drop_body(response: XrpcResponse) -> Flow[None]:
    if isinstance(response.body, (ResponseStream, AsyncResponseStream)):
        yield call(response.body.close)

    response.status = int(HTTPStatus.NOT_MODIFIED)
    response.body = b''
    for name in ('content-type', 'content-length'):
        response.headers.pop(name, None)
