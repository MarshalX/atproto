"""Middleware of XRPC servers. The same object works in ``XrpcServer`` and in ``AsyncXrpcServer``.

Names are imported on first access.
"""

import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_server.middleware.access_log import AccessLog
    from atproto_server.middleware.cache import Cache
    from atproto_server.middleware.cors import CORS
    from atproto_server.middleware.metrics import CallRecord, Metrics, prometheus_metrics
    from atproto_server.middleware.rate_limit import RateLimit, Window
    from atproto_server.middleware.rate_limit_stores import (
        AsyncRedisRateLimitStore,
        MemoryRateLimitStore,
        RateLimitStore,
        RedisRateLimitStore,
        Usage,
    )
    from atproto_server.middleware.request_id import RequestId
    from atproto_server.middleware.tracing import Tracing, opentelemetry_tracing

__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_server.middleware.access_log': ('AccessLog',),
        'atproto_server.middleware.cache': ('Cache',),
        'atproto_server.middleware.cors': ('CORS',),
        'atproto_server.middleware.metrics': ('CallRecord', 'Metrics', 'prometheus_metrics'),
        'atproto_server.middleware.rate_limit': ('RateLimit', 'Window'),
        'atproto_server.middleware.rate_limit_stores': (
            'AsyncRedisRateLimitStore',
            'MemoryRateLimitStore',
            'RateLimitStore',
            'RedisRateLimitStore',
            'Usage',
        ),
        'atproto_server.middleware.request_id': ('RequestId',),
        'atproto_server.middleware.tracing': ('Tracing', 'opentelemetry_tracing'),
    },
)

__all__ = [
    'CORS',
    'AccessLog',
    'AsyncRedisRateLimitStore',
    'Cache',
    'CallRecord',
    'MemoryRateLimitStore',
    'Metrics',
    'RateLimit',
    'RateLimitStore',
    'RedisRateLimitStore',
    'RequestId',
    'Tracing',
    'Usage',
    'Window',
    'opentelemetry_tracing',
    'prometheus_metrics',
]
