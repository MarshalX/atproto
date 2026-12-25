import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, serve_asgi


class QuartHarness(Harness):
    name = 'quart'
    is_async = True
    features = frozenset(Feature)
    requires = ('quart', 'uvicorn')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.quart import mount_xrpc
        from quart import Quart

        app = Quart(__name__)
        mount_xrpc(app, server)
        return serve_asgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.quart import mount_xrpc, require_auth
        from quart import Quart, request

        app = Quart(__name__)

        @app.while_serving
        async def lifespan() -> t.AsyncGenerator[None, None]:
            events.append('app started')
            yield
            events.append('app stopped')

        @app.before_request
        async def read_body() -> None:
            await request.get_data()

        @app.get('/me')
        @require_auth(auth, lxm=ROUTE_LXM)
        async def me(user: str) -> str:
            return user

        @app.get('/open')
        async def show_open() -> str:
            return 'open'

        mount_xrpc(app, server)
        return serve_asgi(app)
