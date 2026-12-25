---
description: "Serve AT Protocol XRPC methods inside of Flask, Django, FastAPI, Starlette, aiohttp, Falcon, Sanic, Tornado and other Python web frameworks."
seo_title: "XRPC server in Flask, Django and FastAPI"
---

# Using a web framework

A server can live inside of an application that you already have. `mount_xrpc(app, server)` adds its methods, its health check and paths such as `/.well-known/did.json`. Your own routes stay as they are.

```{literalinclude} ../../../examples/server_frameworks/fastapi_app.py
:language: python
:start-at: import os
```

There is [a runnable example for every framework](https://github.com/MarshalX/atproto/tree/main/examples/server_frameworks). Each has the same method and the same ordinary route.

## Supported frameworks

Import the functions from the module of the framework, such as `atproto_server.ext.flask`.

| Framework  | Oldest version | Server            | WebSocket                         | Auth in ordinary routes              |
| ---------- | -------------- | ----------------- | --------------------------------- | ------------------------------------ |
| aiohttp    | 3.11.11        | `AsyncXrpcServer` | yes                               | `@require_auth(auth)`                |
| BlackSheep | 2.0.0          | `AsyncXrpcServer` | yes                               | `@require_auth(auth)`                |
| Bottle     | 0.12.1         | `XrpcServer`      | [separately](#subscriptions)      | `@require_auth(auth)`                |
| Django     | 4.2            | both              | [with a wrapper](#django)         | `@require_auth(auth)`                |
| Falcon     | 4.0.0          | both              | only `falcon.asgi.App`            | `@require_auth(auth)`                |
| FastAPI    | 0.109.0        | `AsyncXrpcServer` | yes                               | `user = depends(auth)`               |
| Flask      | 2.0            | `XrpcServer`      | [separately](#subscriptions)      | `@require_auth(auth)`                |
| Litestar   | 2.9.0          | `AsyncXrpcServer` | yes                               | `dependencies={'user': provide(auth)}` |
| Pyramid    | 2.0            | `XrpcServer`      | [separately](#subscriptions)      | `@require_auth(auth)`                |
| Quart      | 0.19.9         | `AsyncXrpcServer` | yes                               | `@require_auth(auth)`                |
| Sanic      | 25.3.0         | `AsyncXrpcServer` | yes                               | `@require_auth(auth)`                |
| Starlette  | 0.35.0         | `AsyncXrpcServer` | yes                               | `@require_auth(auth)`                |
| Tornado    | 6.1            | `AsyncXrpcServer` | yes                               | `@require_auth(auth)`                |

Without a framework, use `server.wsgi()` or `server.asgi()`: see [Deployment](server.md#deployment).

Every module also has `mount_oauth(app, login)` for [the routes of a login](oauth.md), and `get_request(ctx)`, which gives a method the request of the framework.

## Authentication in ordinary routes

The same `auth` protects methods and your own routes. The credentials come as an argument:

```python
from atproto_server.auth import ServiceAuth, ServiceCredentials
from atproto_server.ext.flask import require_auth
from flask import Flask

app = Flask(__name__)
DID = 'did:web:api.example.com'
auth = ServiceAuth([DID, f'{DID}#my_app'])


@app.get('/me')
@require_auth(auth, lxm='com.example.me')
def me(user: ServiceCredentials) -> str:
    return user.did
```

An ordinary route has no NSID, so name the method that a service token must be issued for in `lxm=`. Other kinds of authentication do not need it. The audience has two forms because [a PDS names only the DID today](server.md#authentication).

A refusal looks like an error of a method. Only in a FastAPI or Litestar application without `mount_xrpc` does it have the body of other errors of that framework.

## Subscriptions

Flask, Bottle, Pyramid and `falcon.App` run under WSGI, which has no WebSocket. If the server has subscriptions, `mount_xrpc` raises an error, so that they do not go missing unnoticed. Pass `subscriptions='skip'` and run `server.serve_subscriptions()` in a second process.

## Prefixes

Clients expect `/xrpc/` at the root of the host. If something else adds a prefix in front of it:

- Flask takes a `Blueprint` with a `url_prefix` instead of the application.
- Bottle and aiohttp mount an application of its own: `app.mount()` and `app.add_subapp()`.
- Pyramid calls `mount_xrpc` in a function for `config.include()` with a `route_prefix`.
- Django takes a separate list of URL patterns for `include()`.
- Tornado has `mount_xrpc(app, server, root_path='/api')`.
- BlackSheep, Sanic and `falcon.asgi.App` have no such prefix.

Starlette and FastAPI do not start an application that is mounted into another one, so its lifespans do not run.

## Notes on single frameworks

In Starlette, FastAPI, Litestar, BlackSheep and Sanic, the server cannot see that middleware has taken a part of a body without `Content-Length`, and the method gets only the rest or waits for it: read the whole body in a way that keeps it, such as `await request.body()`, or leave it alone.

### Bottle

A hook may read `request.body`, and the method still gets it. Do not read `environ['wsgi.input']` there: the server does not notice it, and the call fails as if the client had left, or misses that part if the body has no `Content-Length`.

### Django

`mount_xrpc` takes `urlpatterns` instead of an application. For subscriptions, lifespans and body limits of an `AsyncXrpcServer`, wrap the application in `asgi.py`:

```python
from atproto_server.ext.django import wrap_asgi_application
from django.core.asgi import get_asgi_application

from project.urls import server

application = wrap_asgi_application(get_asgi_application(), server)
```

Without the wrapper, a response in parts stays open when the client leaves before its first part is sent.

Django REST Framework (3.14 or later) and Django Ninja (1.0 or later) have an `authentication(auth)` of their own in `atproto_server.ext.django_rest_framework` and `atproto_server.ext.django_ninja`. For Ninja, also call `add_error_handlers(api)`: without it, a refusal has only the status and a message, not the `WWW-Authenticate` header and the error of XRPC.

### Falcon

`falcon.asgi.App` cannot answer a refused WebSocket with an error, only close it.

Do not read the body in middleware, for example with `req.media`: Falcon does not keep it, and the method answers with a 500.

### Flask

A hook may call `request.get_data()` or `request.get_json()`, and the method still gets the body. Flask does not keep what `request.form` parses, so with a form as the body the method then answers with a 500.

WSGI middleware between the server and your methods that reads a part of the body and puts it back in front also gets a 500: read the body completely and replace `wsgi.input`, or wrap `app.wsgi_app` after `mount_xrpc`, so that the middleware runs outside.

### Quart

`before_request` and `after_request` do not run for methods. Use middleware of the server.

### Sanic

`RESPONSE_TIMEOUT` of Sanic limits the time of methods too.

### Tornado

Tornado does not start the lifespans of the server. If it has any, await `server.startup()` before you listen and `server.shutdown()` at the end.

:::{attention}
The access log of Tornado prints query strings, which may carry tokens. Pass your own `log_function` to `Application`, as [the example](https://github.com/MarshalX/atproto/blob/main/examples/server_frameworks/tornado_app.py) does.
:::
