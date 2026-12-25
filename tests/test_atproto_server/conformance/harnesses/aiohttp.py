import contextlib
import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness
from tests.test_atproto_server.conformance.loop import serve_in_loop

if t.TYPE_CHECKING:
    from aiohttp import web


class AiohttpHarness(Harness):
    name = 'aiohttp'
    is_async = True
    features = frozenset(Feature)
    requires = ('aiohttp',)

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        from aiohttp import web

        return serve_in_loop(lambda: _listen(web.Application(), server, mount))

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        return serve_in_loop(lambda: _listen(_create_app(auth, events), server, ''))


def _create_app(auth: t.Any, events: t.List[str]) -> 'web.Application':
    from aiohttp import web
    from atproto_server.ext.aiohttp import require_auth

    @require_auth(auth, lxm=ROUTE_LXM)
    async def show_caller(_: web.Request, credentials: str) -> web.Response:
        return web.Response(text=credentials)

    async def show_text(_: web.Request) -> web.Response:
        return web.Response(text='open')

    async def record_start(_: web.Application) -> None:
        events.append('app started')

    async def record_stop(_: web.Application) -> None:
        events.append('app stopped')

    @web.middleware
    async def read_body(
        request: web.Request, handler: t.Callable[[web.Request], t.Awaitable[web.StreamResponse]]
    ) -> web.StreamResponse:
        await request.read()
        return await handler(request)

    app = web.Application(middlewares=[read_body])
    app.add_routes([web.get('/me', show_caller), web.get('/open', show_text)])
    app.on_startup.append(record_start)
    app.on_cleanup.append(record_stop)
    return app


@contextlib.asynccontextmanager
async def _listen(app: 'web.Application', server: AnyServer, mount: str) -> t.AsyncGenerator[int, None]:
    from aiohttp import web
    from atproto_server.ext.aiohttp import mount_xrpc

    assert isinstance(server, AsyncXrpcServer)
    mount_xrpc(app, server)
    if mount:
        outer = web.Application()
        outer.add_subapp(mount, app)
        app = outer

    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, '127.0.0.1', 0).start()
        yield runner.addresses[0][1]
    finally:
        await runner.cleanup()
