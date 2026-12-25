---
description: "Build an AT Protocol XRPC server in Python: typed handlers, service authentication, errors, rate limits, middleware, subscriptions, tests and deployment."
seo_title: "Build an AT Protocol (XRPC) server in Python"
---

# Building a server

An XRPC server answers calls of lexicon methods: an API of your own, or methods of `app.bsky` and `com.atproto` that you implement yourself. You write one function for each method. The server parses and checks what comes in, authenticates the caller, and turns results and exceptions into responses.

For a feed, start with [Building a feed generator](feed-generator.md), which needs even less code.

## A first server

```python
from atproto import models
from atproto_server import Context, XrpcServer
from atproto_server.exceptions import InvalidRequestError

server = XrpcServer()

HANDLES = {'alice.example.com': 'did:plc:abc'}


@server.query(models.ComAtprotoIdentityResolveHandle)
def resolve_handle(
    params: models.ComAtprotoIdentityResolveHandle.ServerParams, ctx: Context
) -> models.ComAtprotoIdentityResolveHandle.Response:
    did = HANDLES.get(params.handle)
    if did is None:
        raise InvalidRequestError('Unknown handle', error='HandleNotFound')

    return models.ComAtprotoIdentityResolveHandle.Response(did=did)


if __name__ == '__main__':
    server.run(port=8000)  # for development
```

`server.run()` needs a web server: `pip install waitress`, or `uvicorn` for an asynchronous server.

```bash
curl 'http://127.0.0.1:8000/xrpc/com.atproto.identity.resolveHandle?handle=alice.example.com'
```

There are two servers with the same methods. [XrpcServer](#atproto_server.server.XrpcServer) is for ordinary functions, and [AsyncXrpcServer](#atproto_server.async_server.AsyncXrpcServer) for `async def`. The asynchronous one also takes ordinary functions and runs them in threads.

To serve methods of your own lexicons, generate their models first: see [Custom lexicons](../cli/custom-lexicons.md).

## Methods

`@server.query`, `@server.procedure` and `@server.subscription` take the model module of a method. The function gets, in this order, what the lexicon declares:

`params`
: Parameters of the URL, as `ServerParams`. Defaults of the lexicon are filled in. Left out if the method has none.

`data`
: Body of a procedure, as `Data`. For a method with raw input it is `bytes`, or a [BodyStream](#atproto_server.http.BodyStream) if you register the method with `stream=True`. Left out if the method has no input.

`ctx`
: The [Context](#atproto_server.context.Context) of the call: `ctx.auth` has the credentials, `ctx.request` the headers and the address of the client, and `ctx.response_headers` takes headers for the response.

A request that does not match the lexicon gets a 400 and never reaches your function. Return the `Response` of the module, or nothing if the method has no output. To set headers on one result, return `Reply(response, headers={...})`. For raw output return `bytes`, an iterator of `bytes`, or a [File](#atproto_server.http.File).

Subscriptions are generators that yield messages. They need WebSocket, so an ASGI server.

A client chooses how messages are framed with the `Sec-WebSocket-Protocol` header: `xrpc.v0.cbor` for DAG-CBOR, or `xrpc.v1.json` for JSON. The first one in the header that the server knows is used. If it names neither, the server uses CBOR, unless the lexicon names another one in `subprotocol`. `xrpc.v1.json` follows [a draft proposal](https://github.com/bluesky-social/proposals/tree/main/0015-json-subscriptions) and is experimental: it may change.

In a larger project, register methods on an `XrpcRouter` in each module and add them with `server.include(router)`. `server.missing(models.ids, 'com.example.')` lists methods of your lexicons that nobody serves yet, which makes a good test.

:::{note}
Pyrefly 1.5.3 with `preset = "all"` reports `partially-unknown-type` for the decorator of an `async def` function, although the types are right. Add `# pyrefly: ignore[partially-unknown-type]` to the line of the decorator.
:::

### Checking your own output

What a handler returns is checked against the lexicon as well. `validate_output` of the server decides what happens when it does not match:

- `'log'`, the default, logs a warning and sends the output anyway.
- `'raise'` answers with a 500. Use it in tests.
- `'off'` checks nothing.

The check costs CPU time in proportion to the size of the output. For `getFeedSkeleton`, called without a web server and sockets, one request took this many million CPU instructions:

| Posts in the output | `'off'` | `'log'` | Ratio |
|---|---|---|---|
| 1 | 0.9 | 1.0 | 1.1 |
| 50 | 3.1 | 6.2 | 2.0 |

A handler that queries a database spends more than that elsewhere, so the share is smaller in practice. Choose `'off'` when a server returns large pages, CPU time is what limits it, and your tests run with `'raise'`.

## Authentication

Pass `auth=` to a method. Without it, anyone can call the method.

```python
from atproto_server.auth import ServiceAuth, ServiceCredentials

MUTES: set[tuple[str, str]] = set()

DID = 'did:web:api.example.com'
auth = ServiceAuth([DID, f'{DID}#my_app'])


@server.procedure(models.AppBskyGraphMuteActor, auth=auth)
def mute_actor(data: models.AppBskyGraphMuteActor.Data, ctx: Context[ServiceCredentials]) -> None:
    MUTES.add((ctx.auth.did, data.actor))
```

[ServiceAuth](#atproto_server.auth.service.ServiceAuth) accepts the tokens that a PDS signs for its users when it passes their calls to your service. Accept both forms of the audience: today a PDS names only the DID in the token, and the form with the ID of the service is where the protocol goes.

A token can be used again until it expires. `replay_store=MemoryReplayStore()` refuses the second use, as long as the server is a single process. Several need a [ReplayStore](#atproto_server.auth.replay.ReplayStore) on a shared database.

`BearerAuth` checks any other token with a function of yours, `AdminAuth` a password, and OAuth has [a guide of its own](oauth.md). All of them combine:

- `auth.optional()` lets callers without credentials in, and `ctx.auth` is then `None`. Wrong credentials are still refused.
- `any_of(first, second)` accepts either kind.
- `auth.require(lambda user: user.did in MEMBERS)` answers 403 to everybody else.

To use the same `auth` for many methods, pass it as `prefix_auth=` to a router or a server. An asynchronous server has counterparts such as `AsyncServiceAuth`.

### Let a PDS find your service

A PDS looks up the address of your service in its DID document. With a `did:web`, serve the document yourself:

```python
from atproto_server.well_known import DidService, DidWebDocument

document = DidWebDocument(DID, services=[DidService('#my_app', 'MyAppService')])
server.http_routes.update(document.http_routes)
```

It is at `/.well-known/did.json` and names the host of the DID, which the PDS has to reach over HTTPS. With a `did:plc`, add the service to the document in the PLC directory instead.

A client then calls the service through the PDS of its account:

```python
from atproto import Client


def mute(client: Client, actor: str) -> None:
    client.with_proxy('my_app', DID).app.bsky.graph.mute_actor({'actor': actor})
```

## Errors

Raise an exception from `atproto_server.exceptions` to answer with an error:

| Exception             | Status | Name                     |
| --------------------- | ------ | ------------------------ |
| `InvalidRequestError` | 400    | `InvalidRequest`         |
| `AuthRequiredError`   | 401    | `AuthenticationRequired` |
| `ForbiddenError`      | 403    | `Forbidden`              |
| `NotFoundError`       | 404    | `NotFound`               |
| `RateLimitedError`    | 429    | `RateLimitExceeded`      |
| `UpstreamError`       | 502    | `UpstreamFailure`        |

`error=` replaces the name, for errors that the lexicon declares. Any other exception becomes a 500 with a generic message: the client never sees its text. It goes to the `atproto_server` logger and to the function that you pass as `on_error=`.

To convert exceptions of your own code in one place:

```python
class QuotaError(Exception):
    pass


@server.exception_handler(QuotaError)
def explain_quota(error: QuotaError) -> InvalidRequestError:
    return InvalidRequestError('Quota is used up', error='QuotaExceeded')
```

## Limits

Every request has limits, so that one client cannot take all of the memory or time. Change them for the server, or for one method:

```python
from atproto_server import Limits

small = XrpcServer(limits=Limits(json_body=64 * 1024, handler_timeout=10))
```

`json_body`, `raw_body`
: Largest body in bytes: 1 MB for JSON and 50 MB for anything else.

`body_timeout`
: Seconds in which the whole body must arrive, 300 by default.

`handler_timeout`
: Seconds that your function may take before the client gets a 504. There is no limit by default. An asynchronous function is cancelled. An ordinary one cannot be interrupted, so a long loop should stop when `ctx.cancelled` is true. It also becomes true when the client is gone. Under ASGI this is not seen while more than 1 MiB of the request body waits to be read. Until such a function returns, it keeps its thread. An asynchronous server has a limited number of them, and when all are taken, other ordinary functions wait and may get a 504 too.

[Limits](#atproto_server.routing.Limits) has the rest. `limits=` of a method replaces those of the server as a whole.

## Middleware

A middleware function wraps every call of a method:

```python
import time

from atproto_server import CallNext, XrpcResponse


@server.middleware
def add_timing(ctx: Context[object], call_next: CallNext) -> XrpcResponse:
    started_at = time.perf_counter()
    response = call_next(ctx)
    response.headers['server-timing'] = f'app;dur={(time.perf_counter() - started_at) * 1000:.1f}'
    return response
```

The first one is the outermost. Put a function on a router with `@router.middleware`, or on one method with `middleware=[...]`.

`atproto_server.middleware` has ready ones. The same objects work in both servers:

```python
import logging

from atproto_server.middleware import CORS, AccessLog, Cache, RateLimit, RequestId, Window

logging.basicConfig(level=logging.INFO)  # AccessLog writes at this level, which is off by default

server.middleware(RequestId())
server.middleware(AccessLog())
server.middleware(CORS())
server.middleware(RateLimit(Window(points=3000, seconds=300), key='address'))


@server.query(
    models.AppBskyActorGetProfile,
    middleware=[RateLimit(Window(10, 1), Window(1000, 3600), key='address'), Cache(max_age=60)],
)
def get_profile(
    params: models.AppBskyActorGetProfile.ServerParams, ctx: Context
) -> models.AppBskyActorDefs.ProfileViewDetailed:
    return models.AppBskyActorDefs.ProfileViewDetailed(did='did:plc:abc', handle='alice.example.com')
```

`CORS`
: Lets web pages call the server from a browser. Open to every origin by default. Pass a list of origins to restrict it, and `credentials=True` with such a list if the browser should send cookies.

`RateLimit`
: Answers 429 when a caller is over any of its windows. `key='address'` counts by IP address before authentication, and `key='did'` by account after it. A function can choose any other key, and `points=` sets a price for expensive calls.

`Cache`
: Adds `Cache-Control` and `ETag` to queries, and answers 304 when nothing changed. The answer to a caller with credentials is `private`, so shared caches do not keep it. If the answer depends on another request header, name it in `vary=`.

`RequestId`, `AccessLog`
: An identifier in `X-Request-Id`, and one line in the log for each request. Tokens, bodies and parameters are never logged.

`prometheus_metrics()`, `opentelemetry_tracing()`
: Metrics and traces with the method as a label. They need `prometheus-client` and `opentelemetry-api`. For another system, write `Metrics(function)` or `Tracing(function)`.

`CORS`, `RequestId`, `AccessLog`, `Metrics` and `Tracing` wrap everything that the server answers, unknown methods included, so only a server takes them. If the framework around the server already adds CORS headers, use one of the two and not both.

### Several processes

Limits are counted in memory, so each process of the server counts on its own. To count together, use Redis:

```python
from atproto_server.middleware import RedisRateLimitStore

limit = RateLimit(
    Window(points=3000, seconds=300),
    key='did',
    store=RedisRateLimitStore('redis://localhost:6379/0'),
    name='api',
    on_store_failure='allow',
)
```

It needs `pip install "atproto[redis]"`, and an asynchronous server needs `AsyncRedisRateLimitStore`. You have to choose what happens while Redis is down: `allow` serves calls without a limit, and `refuse` answers 503.

## Startup and shutdown

Open what your functions need in a lifespan. The part before `yield` runs once before the first call, and the rest when the server stops:

```python
import sqlite3
from collections.abc import Iterator

connections: list[sqlite3.Connection] = []


@server.lifespan
def open_database() -> Iterator[None]:
    connections.append(sqlite3.connect(':memory:', check_same_thread=False))
    yield
    connections.pop().close()
```

## Testing

`atproto_testing` calls a server without a network. `test_client` returns the usual `Client`, or `AsyncClient` for an asynchronous server, and `as_=` signs the calls with a made-up account:

```python
import pytest
from atproto_client.exceptions import BadRequestError, UnauthorizedError
from atproto_testing import Identities, run_lifespans, test_client


def test_resolve_handle() -> None:
    client = test_client(server)

    response = client.com.atproto.identity.resolve_handle({'handle': 'alice.example.com'})
    assert response.did == 'did:plc:abc'

    with pytest.raises(BadRequestError):
        client.com.atproto.identity.resolve_handle({'handle': 'unknown.example.com'})


def test_mute_actor() -> None:
    alice = Identities().create('alice.test')

    with run_lifespans(server):
        test_client(server, as_=alice).app.bsky.graph.mute_actor({'actor': 'did:plc:def'})
        assert (alice.did, 'did:plc:def') in MUTES

        with pytest.raises(UnauthorizedError):
            test_client(server).app.bsky.graph.mute_actor({'actor': 'did:plc:def'})
```

The client does not start lifespans, as several clients may share a server. `run_lifespans` does, with `with` or `async with`. A response that does not match its lexicon fails the test, while in production it is only logged.

`subscribe` reads a subscription in the same way:

```python
from atproto_testing import subscribe


@server.subscription(models.ComAtprotoLabelSubscribeLabels)
def subscribe_labels(
    params: models.ComAtprotoLabelSubscribeLabels.ServerParams, ctx: Context
) -> Iterator[models.ComAtprotoLabelSubscribeLabels.Labels]:
    yield models.ComAtprotoLabelSubscribeLabels.Labels(seq=(params.cursor or 0) + 1, labels=[])


def test_subscribe_labels() -> None:
    for message in subscribe(server, models.ComAtprotoLabelSubscribeLabels, {'cursor': 7}):
        assert message.seq == 8
```

For tests that need accounts, records or a firehose, there is a PDS in memory. See [Testing without a network](testing.md).

## Deployment

`server.run()` is for development. In production, give the application to a real server:

- `app = server.wsgi()` for gunicorn or waitress. WSGI has no WebSocket: if you have subscriptions, pass `subscriptions='skip'` and run `server.serve_subscriptions()` in a second process.
- `app = server.asgi()` for uvicorn or hypercorn, with `AsyncXrpcServer`.
- To add the methods to an existing application, call `mount_xrpc(app, server)` from the module of the framework, such as `atproto_server.ext.flask` or `atproto_server.ext.fastapi`. See [Using a web framework](server-frameworks.md).

### Behind a proxy

Behind nginx or a load balancer, every connection comes from the proxy, and `RateLimit` would count all clients as one. Name the proxies, and the server takes the address from their `X-Forwarded-For`:

```python
from atproto_server import TrustedProxies

behind_nginx = XrpcServer(trusted_proxies=['10.0.0.0/8'])
behind_socket = XrpcServer(trusted_proxies=['unix'])  # nginx connects through a Unix socket
behind_traefik = XrpcServer(trusted_proxies=TrustedProxies(['10.0.0.5'], header='forwarded'))
```

Without `trusted_proxies` the header is ignored, because anyone can send it.

Waitress removes the header before the server sees it. Turn that off, and leave the decision to `trusted_proxies`:

```bash
waitress-serve --listen=127.0.0.1:8000 --no-clear-untrusted-proxy-headers module:app
```

:::{attention}
List only addresses that really are your proxies, and name the header that they write. A client that you trust by mistake can pretend to have any address.
:::

Some servers replace the address by themselves. Let only one of the two do it. uvicorn does it by default for connections from the same machine: start it with `--no-proxy-headers` if you use `trusted_proxies`.
