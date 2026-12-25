---
description: "Reference of XrpcServer, AsyncXrpcServer and routers: handlers of queries, procedures and subscriptions, and running the server."
---

# Servers and routers

There are two servers with the same methods. `XrpcServer` is for ordinary functions and WSGI, `AsyncXrpcServer` for `async def` and ASGI. How to use them is in [Building a server](../guides/server.md).

A server is also a router: `query`, `procedure`, `include` and the other methods of [XrpcRouter](#atproto_server.XrpcRouter) and [AsyncXrpcRouter](#atproto_server.AsyncXrpcRouter) work on both.

## Synchronous

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: XrpcServer
   :members: wsgi, exception_handler, missing, openapi, startup, shutdown, handle, handle_http_route, connect, serve_subscriptions, run

.. autoclass:: XrpcRouter
   :members:
   :inherited-members:
   :exclude-members: is_async
```

## Asynchronous

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: AsyncXrpcServer
   :members: asgi, exception_handler, missing, openapi, startup, shutdown, handle, handle_http_route, connect, serve_subscriptions, run

.. autoclass:: AsyncXrpcRouter
   :members:
   :inherited-members:
   :exclude-members: is_async
```

## Context of a call

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: Context
   :members:
   :show-inheritance:

.. autoclass:: AcceptedLabeler
   :members:
   :show-inheritance:
```

## Types of middleware functions

```{eval-rst}
.. py:currentmodule:: atproto_server

.. py:type:: Middleware

   Function that takes the :class:`Context` and :type:`CallNext`, and returns the :class:`XrpcResponse`.

.. py:type:: CallNext

   Function that takes the :class:`Context`, serves the call and returns its :class:`XrpcResponse`.

.. py:type:: AsyncMiddleware

   Counterpart of :type:`Middleware` for :class:`AsyncXrpcServer`. It is an ``async def`` function.

.. py:type:: AsyncCallNext

   Counterpart of :type:`CallNext` for :class:`AsyncXrpcServer`. Its result must be awaited.
```

## Limits

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: Limits
   :members:
   :show-inheritance:
```

## Address of the client

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: TrustedProxies
   :members:
   :show-inheritance:
```
