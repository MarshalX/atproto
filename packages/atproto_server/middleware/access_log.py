"""Log of requests."""

import json
import logging
import typing as t

import typing_extensions as te

from atproto_server.middleware._base import PROXIED_METHOD, UNKNOWN_METHOD, Exchange, Observer, get_caller_did

_MAX_LENGTH: t.Final = 200
_UNNAMED_METHODS: t.Final = (UNKNOWN_METHOD, PROXIED_METHOD)


class AccessLog(Observer):
    """Logs one line for each request, with the fields as a dictionary in ``record.xrpc``.

    Tokens, bodies and parameters are never logged. The duration of a streamed response ends with its first part,
    and that of a subscription when it is accepted.

    Args:
        logger: Where to log. ``atproto_server.access`` by default.
        level: Level of the records.
    """

    def __init__(self, logger: t.Optional[logging.Logger] = None, *, level: int = logging.INFO) -> None:
        self._logger = logger or logging.getLogger('atproto_server.access')
        self._level = level

    @te.override
    def _observe(self, exchange: Exchange, status: int, duration: float) -> None:
        request = exchange.request
        fields: t.Dict[str, t.Union[str, int, float, None]] = {
            'client': _escape(request.client),
            'http_method': _escape(request.method),
            'method': exchange.name,
            'requested': _escape(request.nsid) if exchange.name in _UNNAMED_METHODS else None,
            'status': status,
            'duration_ms': round(duration * 1000, 1),
            'did': _escape(get_caller_did(exchange.ctx)),
            'request_id': request.id,
            'user_agent': _escape(request.headers.get('user-agent')),
        }
        text = ' '.join(f'{name}="{value}"' for name, value in fields.items() if value is not None)
        self._logger.log(self._level, '%s', text, extra={'xrpc': fields})


def _escape(text: t.Optional[str]) -> t.Optional[str]:
    """Shorten text from outside and escape what could forge another line or another field."""
    if text is None:
        return None

    return json.dumps(text[:_MAX_LENGTH])[1:-1].replace('\x7f', '\\u007f')
