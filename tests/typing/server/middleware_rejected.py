from atproto_server import AsyncXrpcServer, Context, XrpcResponse, XrpcRouter, XrpcServer
from atproto_server.middleware import (
    CORS,
    MemoryRateLimitStore,
    RateLimit,
    RequestId,
    Window,
    opentelemetry_tracing,
    prometheus_metrics,
)

from tests.typing.server.lexicons import query_plain

window = Window(10, 60)

XrpcRouter().middleware(CORS())  # pyrefly: ignore
XrpcServer().query(query_plain, middleware=[RequestId()])  # pyrefly: ignore
RateLimit(window)  # pyrefly: ignore
RateLimit(window, key='ip')  # pyrefly: ignore
RateLimit(window, key='did', store=MemoryRateLimitStore())  # pyrefly: ignore
RateLimit(window, key='did', store=MemoryRateLimitStore(), name='a', on_store_failure='open')  # pyrefly: ignore
prometheus_metrics('registry')  # pyrefly: ignore
opentelemetry_tracing('provider')  # pyrefly: ignore


@AsyncXrpcServer().middleware  # pyrefly: ignore
def function(ctx: Context[object], call_next: object) -> XrpcResponse:
    return XrpcResponse()
