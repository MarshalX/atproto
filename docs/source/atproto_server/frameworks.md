---
description: "Reference of the adapters that mount a Python XRPC server in Flask, Django, FastAPI, Starlette, aiohttp and other web frameworks."
---

# Web frameworks

One module for each framework. All of them mount a server in an application with `mount_xrpc`, or authenticate callers of ordinary routes. Examples for every framework are in [Using a web framework](../guides/server-frameworks.md).

:::{note}
The frameworks are optional. The SDK does not install them, and each module needs only its own.
:::

## Flask

```{eval-rst}
.. automodule:: atproto_server.ext.flask
   :members:
```

## Django

```{eval-rst}
.. automodule:: atproto_server.ext.django
   :members:
   :exclude-members: build_request, to_response
```

## Django REST Framework

```{eval-rst}
.. automodule:: atproto_server.ext.django_rest_framework
   :members:
```

## Django Ninja

```{eval-rst}
.. automodule:: atproto_server.ext.django_ninja
   :members:
```

## FastAPI

```{eval-rst}
.. automodule:: atproto_server.ext.fastapi
   :members:
```

## Starlette

```{eval-rst}
.. automodule:: atproto_server.ext.starlette
   :members:
   :exclude-members: to_response
```

## Litestar

```{eval-rst}
.. automodule:: atproto_server.ext.litestar
   :members:
```

## Quart

```{eval-rst}
.. automodule:: atproto_server.ext.quart
   :members:
```

## aiohttp

```{eval-rst}
.. automodule:: atproto_server.ext.aiohttp
   :members:
   :exclude-members: build_request, send_response
```

## Sanic

```{eval-rst}
.. automodule:: atproto_server.ext.sanic
   :members:
```

## BlackSheep

```{eval-rst}
.. automodule:: atproto_server.ext.blacksheep
   :members:
```

## Falcon

```{eval-rst}
.. automodule:: atproto_server.ext.falcon
   :members:
```

## Tornado

```{eval-rst}
.. automodule:: atproto_server.ext.tornado
   :members:
   :exclude-members: build_request, send_response
```

## Bottle

```{eval-rst}
.. automodule:: atproto_server.ext.bottle
   :members:
```

## Pyramid

```{eval-rst}
.. automodule:: atproto_server.ext.pyramid
   :members:
```

## Without a framework

`server.wsgi()` and `server.asgi()` create these applications, and `server.serve_subscriptions()` runs the WebSocket server.

```{eval-rst}
.. automodule:: atproto_server.ext.wsgi
   :members: WsgiApp, WsgiLifespan

.. automodule:: atproto_server.ext.asgi
   :members: AsgiApp

.. automodule:: atproto_server.ext.websockets
   :members:
```
