"""Server side of XRPC.

Names are imported on first access, so using only the JWT helpers does not load the server.
"""

import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncCallNext, AsyncMiddleware, AsyncXrpcRouter, AsyncXrpcServer
    from atproto_server.client_address import TrustedProxies
    from atproto_server.context import AcceptedLabeler, Context
    from atproto_server.http import (
        AsyncBodyStream,
        BodyStream,
        File,
        Headers,
        Redirect,
        Reply,
        XrpcRequest,
        XrpcResponse,
    )
    from atproto_server.routing import Limits
    from atproto_server.server import CallNext, Middleware, XrpcRouter, XrpcServer

__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_server.async_server': ('AsyncCallNext', 'AsyncMiddleware', 'AsyncXrpcRouter', 'AsyncXrpcServer'),
        'atproto_server.client_address': ('TrustedProxies',),
        'atproto_server.context': ('AcceptedLabeler', 'Context'),
        'atproto_server.http': (
            'AsyncBodyStream',
            'BodyStream',
            'File',
            'Headers',
            'Redirect',
            'Reply',
            'XrpcRequest',
            'XrpcResponse',
        ),
        'atproto_server.routing': ('Limits',),
        'atproto_server.server': ('CallNext', 'Middleware', 'XrpcRouter', 'XrpcServer'),
    },
)

__all__ = [
    'AcceptedLabeler',
    'AsyncBodyStream',
    'AsyncCallNext',
    'AsyncMiddleware',
    'AsyncXrpcRouter',
    'AsyncXrpcServer',
    'BodyStream',
    'CallNext',
    'Context',
    'File',
    'Headers',
    'Limits',
    'Middleware',
    'Redirect',
    'Reply',
    'TrustedProxies',
    'XrpcRequest',
    'XrpcResponse',
    'XrpcRouter',
    'XrpcServer',
]
