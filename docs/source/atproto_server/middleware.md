---
description: "Reference of middleware for the Python XRPC server: CORS, caching, rate limits, access logs, metrics and tracing."
---

# Middleware

Ready-made middleware. The same object works in `XrpcServer` and in `AsyncXrpcServer`. How to combine it, and how to write your own, is in [Building a server](../guides/server.md#middleware).

## Browsers and caching

```{eval-rst}
.. currentmodule:: atproto_server.middleware

.. autoclass:: CORS
   :members:
   :exclude-members: answers_options, request_flow
   :show-inheritance:

.. autoclass:: Cache
   :members:
   :exclude-members: call_flow
   :show-inheritance:
```

## Rate limits

Counters live in the memory of the process by default. The stores for Redis need the `redis` extra: `pip install "atproto[redis]"`.

```{eval-rst}
.. currentmodule:: atproto_server.middleware

.. autoclass:: RateLimit
   :members:
   :exclude-members: needs_async, call_flow
   :show-inheritance:

.. autoclass:: Window
   :members:
   :show-inheritance:

.. autoclass:: RateLimitStore
   :members:
   :show-inheritance:

.. autoclass:: MemoryRateLimitStore
   :members:
   :show-inheritance:

.. autoclass:: RedisRateLimitStore
   :members:
   :show-inheritance:

.. autoclass:: AsyncRedisRateLimitStore
   :members:
   :show-inheritance:

.. autoclass:: Usage
   :members:
   :show-inheritance:
```

## Logs, metrics and traces

`prometheus_metrics` needs `prometheus-client`, and `opentelemetry_tracing` needs `opentelemetry-api`. Neither is installed with the SDK.

```{eval-rst}
.. currentmodule:: atproto_server.middleware

.. autoclass:: RequestId
   :members:
   :exclude-members: request_flow
   :show-inheritance:

.. autoclass:: AccessLog
   :members:
   :show-inheritance:

.. autoclass:: Metrics
   :members:
   :show-inheritance:

.. autoclass:: CallRecord
   :members:
   :show-inheritance:

.. autoclass:: Tracing
   :members:
   :exclude-members: request_flow
   :show-inheritance:

.. autofunction:: prometheus_metrics

.. autofunction:: opentelemetry_tracing
```
