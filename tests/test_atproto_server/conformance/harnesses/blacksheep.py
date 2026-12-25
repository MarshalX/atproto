import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, serve_asgi


class BlackSheepHarness(Harness):
    name = 'blacksheep'
    is_async = True
    # BlackSheep compares its mount points with the whole path, prefix included
    features = frozenset(Feature) - {Feature.MOUNT}
    requires = ('blacksheep', 'uvicorn')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.blacksheep import mount_xrpc
        from blacksheep import Application, Router

        app = Application(router=Router())
        mount_xrpc(app, server)
        return serve_asgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.blacksheep import mount_xrpc, require_auth
        from blacksheep import Application, Request, Response, Router, text

        app = Application(router=Router())

        async def lifespan() -> t.AsyncGenerator[None, None]:
            events.append('app started')
            yield
            events.append('app stopped')

        app.lifespan(lifespan)

        async def read_body(request: Request, handler: t.Any) -> Response:
            await request.read()
            return t.cast('Response', await handler(request))

        app.middlewares.append(read_body)

        @app.router.get('/me')
        @require_auth(auth, lxm=ROUTE_LXM)
        async def me(request: Request, user: str) -> Response:
            return text(user)

        @app.router.get('/open')
        async def show_open() -> Response:
            return text('open')

        mount_xrpc(app, server)
        return serve_asgi(app)
