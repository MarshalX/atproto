"""Identifiers of requests."""

import re
import typing as t
import uuid

import typing_extensions as te
from atproto_core._effects import Flow

from atproto_server.http import XrpcRequest, XrpcResponse
from atproto_server.middleware._base import Exchange, NextAnswer, RequestMiddleware

_HEADER: t.Final = 'x-request-id'
_ID_REGEX: t.Final = re.compile(r'[A-Za-z0-9._\-]{1,128}')


class RequestId(RequestMiddleware):
    """Gives every request an identifier: ``ctx.request.id``, the ``X-Request-Id`` header and the logs have it.

    Args:
        trust_header: Keep the identifier that the request already has. Only behind a proxy that sets the header,
            as clients could otherwise choose it.
    """

    def __init__(self, *, trust_header: bool = False) -> None:
        self._trust_header = trust_header

    @te.override
    def request_flow(self, exchange: Exchange, call_next: NextAnswer) -> Flow[XrpcResponse]:
        request_id = self._get_id(exchange.request)
        exchange.request.id = request_id

        response = yield from call_next()
        response.headers[_HEADER] = request_id
        return response

    def _get_id(self, request: XrpcRequest) -> str:
        given = request.headers.get(_HEADER, '')
        return given if self._trust_header and _ID_REGEX.fullmatch(given) else uuid.uuid4().hex
