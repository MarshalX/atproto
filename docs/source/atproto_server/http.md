---
description: "Reference of requests and responses of the Python XRPC server: context of a call, headers, bodies and streams."
---

# Requests and responses

The servers do not depend on a web framework, so they have types of their own for HTTP. A handler meets them in `ctx.request` and `ctx.response_headers`, and when it takes or returns something other than JSON.

## Request

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: XrpcRequest
   :members:
   :show-inheritance:

.. autoclass:: Headers
   :members:
   :show-inheritance:

.. autoclass:: BodyStream
   :members:
   :show-inheritance:

.. autoclass:: AsyncBodyStream
   :members:
   :show-inheritance:
```

## Response

```{eval-rst}
.. currentmodule:: atproto_server

.. autoclass:: Reply
   :members:
   :show-inheritance:

.. autoclass:: File
   :members:
   :show-inheritance:

.. autoclass:: Redirect
   :members:
   :show-inheritance:

.. autoclass:: XrpcResponse
   :members:
   :show-inheritance:
```
