---
description: "Reference of the AT Protocol server toolkit for Python: XrpcServer, AsyncXrpcServer, authentication, feed generators and labelers."
---

# Server

The service side of the SDK: XRPC servers for any lexicon, authentication of the calls that arrive, and ready-made feed generators and labelers.

```python
from atproto import models
from atproto_server import Context, XrpcServer

server = XrpcServer()


@server.query(models.ComAtprotoIdentityResolveHandle)
def resolve_handle(
    params: models.ComAtprotoIdentityResolveHandle.ServerParams, ctx: Context
) -> models.ComAtprotoIdentityResolveHandle.Response:
    return models.ComAtprotoIdentityResolveHandle.Response(did='did:plc:abc')


if __name__ == '__main__':
    server.run(port=8000)  # for development
```

:::{tip}
To learn how to use it, start with [Building a server](../guides/server.md). These pages are the reference. If you only make requests, you need [the client](../atproto_client/index.md) instead.
:::

[Servers and routers](server.md)
: `XrpcServer`, `AsyncXrpcServer`, their routers, the context of a call, and limits.

[Requests and responses](http.md)
: Headers, raw bodies, files and redirects.

[Authentication](auth.md)
: Service tokens, bearer tokens, passwords, login with OAuth, and the JWT functions underneath.

[Middleware](middleware.md)
: CORS, rate limits, caching, logs, metrics and traces.

[Web frameworks](frameworks.md)
: One module for each framework that a server can be mounted in. The frameworks are optional and are not installed with the SDK.

[Feeds](feeds.md), [Labels](labels.md), [Events](events.md)
: Routers of a feed generator and of a labeler, and the log behind a subscription of your own.

[Well-known documents](well-known.md)
: The DID document of a `did:web`, and the proof of a handle.

[Proxy](proxy.md)
: Passes calls that the server does not answer itself to other services.

Exceptions are on [a page with those of all other packages](../exceptions.rst).

```{eval-rst}
.. py:module:: atproto_server
```

## Submodules

```{toctree}
:maxdepth: 4

server
http
auth
middleware
frameworks
feeds
labels
events
well-known
proxy
```
