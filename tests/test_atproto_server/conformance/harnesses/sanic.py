import contextlib
import itertools
import socket
import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, serve_asgi
from tests.test_atproto_server.conformance.loop import serve_in_loop

if t.TYPE_CHECKING:
    from sanic import Sanic

# Sanic refuses two applications with one name
_numbers = itertools.count()


class SanicHarness(Harness):
    name = 'sanic'
    is_async = True
    # Sanic serves its routes only from the root
    features = frozenset(Feature) - {Feature.MOUNT}
    requires = ('sanic',)

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        return self._run(_create_app(server))

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        return self._run(_create_app_with_route(server, auth, events))

    def _run(self, app: 'Sanic[t.Any, t.Any]') -> t.ContextManager[str]:
        return serve_in_loop(lambda: _listen(app))


class SanicAsgiHarness(SanicHarness):
    name = 'sanic-asgi'
    requires = ('sanic', 'uvicorn')

    @te.override
    def _run(self, app: 'Sanic[t.Any, t.Any]') -> t.ContextManager[str]:
        return serve_asgi(app)


def _create_app(server: AnyServer) -> 'Sanic[t.Any, t.Any]':
    assert isinstance(server, AsyncXrpcServer)
    from atproto_server.ext.sanic import mount_xrpc
    from sanic import Sanic

    # without it only the first application of a process starts
    Sanic.test_mode = True
    app = Sanic(f'conformance{next(_numbers)}', configure_logging=False)
    mount_xrpc(app, server)
    return app


def _create_app_with_route(server: AnyServer, auth: t.Any, events: t.List[str]) -> 'Sanic[t.Any, t.Any]':
    from atproto_server.ext.sanic import require_auth
    from sanic import HTTPResponse, Request
    from sanic.response import text

    app = _create_app(server)

    @app.before_server_start
    async def start(_: t.Any) -> None:
        events.append('app started')

    @app.after_server_stop
    async def stop(_: t.Any) -> None:
        events.append('app stopped')

    @app.on_request
    async def read_body(request: Request) -> None:
        await request.receive_body()

    @app.get('/me')
    @require_auth(auth, lxm=ROUTE_LXM)
    async def me(_: Request, user: str) -> HTTPResponse:
        return text(user)

    @app.get('/open')
    async def show_open(_: Request) -> HTTPResponse:
        return text('open')

    return app


@contextlib.asynccontextmanager
async def _listen(app: 'Sanic[t.Any, t.Any]') -> t.AsyncGenerator[int, None]:
    # Sanic takes port 0 for its default one
    sock = socket.create_server(('127.0.0.1', 0))
    port = sock.getsockname()[1]
    listener: t.Any = await app.create_server(sock=sock, return_asyncio_server=True, access_log=False)
    await listener.startup()
    await listener.before_start()
    await listener.after_start()
    try:
        yield port
    finally:
        await listener.before_stop()
        closing = listener.close()
        for connection in list(listener.connections):
            connection.close_if_idle()
        await closing
        await listener.after_stop()
