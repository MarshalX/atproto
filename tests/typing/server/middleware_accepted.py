import typing as t

import typing_extensions as te
from atproto_server import (
    AsyncCallNext,
    AsyncXrpcRouter,
    AsyncXrpcServer,
    CallNext,
    Context,
    TrustedProxies,
    XrpcResponse,
    XrpcRouter,
    XrpcServer,
)
from atproto_server.middleware import (
    CORS,
    AccessLog,
    AsyncRedisRateLimitStore,
    Cache,
    CallRecord,
    MemoryRateLimitStore,
    Metrics,
    RateLimit,
    RedisRateLimitStore,
    RequestId,
    Window,
    opentelemetry_tracing,
    prometheus_metrics,
)
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import get_tracer_provider
from prometheus_client import CollectorRegistry

from tests.typing.server.lexicons import query_plain

window = Window(10, 60)
limit = RateLimit(window, key='address')
servers = (XrpcServer(trusted_proxies=['10.0.0.0/8']), AsyncXrpcServer(trusted_proxies=TrustedProxies(['unix'])))

for server in servers:
    server.middleware(CORS())
    server.middleware(CORS(['https://app.example.com'], credentials=True))
    server.middleware(RequestId())
    server.middleware(AccessLog())
    server.middleware(prometheus_metrics())
    server.middleware(opentelemetry_tracing())
    server.middleware(prometheus_metrics(CollectorRegistry()))
    server.middleware(opentelemetry_tracing(tracer_provider=get_tracer_provider()))
    server.middleware(opentelemetry_tracing(TracerProvider()))
    server.middleware(Cache(60))
    server.middleware(limit)

te.assert_type(XrpcRouter().middleware(limit), RateLimit)
te.assert_type(AsyncXrpcRouter().middleware(Cache(60)), Cache)


def record(call: CallRecord) -> None:
    te.assert_type(call.duration, float)


async def get_key(ctx: Context[t.Any]) -> t.Optional[str]:
    return ctx.request.client


Metrics(record)
RateLimit(window, window, key=get_key, points=lambda ctx: len(ctx.request.query))
RateLimit(window, key='did', store=MemoryRateLimitStore(), name='a', on_store_failure='allow')
RateLimit(window, key='did', store=RedisRateLimitStore('redis://a.test'), name='a', on_store_failure='allow')
RateLimit(window, key='did', store=AsyncRedisRateLimitStore('redis://a.test'), name='a', on_store_failure='refuse')


@servers[0].middleware
def function(ctx: Context[object], call_next: CallNext) -> XrpcResponse:
    return call_next(ctx)


@servers[1].middleware
async def async_function(ctx: Context[object], call_next: AsyncCallNext) -> XrpcResponse:
    return await call_next(ctx)


@servers[0].query(query_plain, middleware=[limit, function, Cache(60)])
def handler(ctx: Context[None]) -> query_plain.Response:
    return query_plain.Response(uri='')


@servers[1].query(query_plain, middleware=[limit, async_function])
async def async_handler(ctx: Context[None]) -> query_plain.Response:
    return query_plain.Response(uri='')
