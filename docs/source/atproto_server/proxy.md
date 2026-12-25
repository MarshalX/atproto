---
description: "Reference of request proxying in the Python XRPC server: passing calls to other AT Protocol services."
---

# Proxy

Passes calls of methods that the server does not have to the service that the client names in the `atproto-proxy` header, and signs them for the caller.

```{eval-rst}
.. currentmodule:: atproto_server.proxy

.. autoclass:: ServiceProxy
   :members:
   :exclude-members: is_async, create_route

.. autoclass:: AsyncServiceProxy
   :members:
   :exclude-members: is_async, create_route

.. autoclass:: ProxyRule
   :members:

.. autoclass:: ProxySigner
   :members:
```
