import contextlib
import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, serve_asgi


class LitestarHarness(Harness):
    name = 'litestar'
    is_async = True
    features = frozenset(Feature)
    requires = ('litestar', 'uvicorn')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.litestar import mount_xrpc
        from litestar import Litestar

        app = Litestar()
        mount_xrpc(app, server)
        return serve_asgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.litestar import mount_xrpc, provide
        from litestar import Litestar, MediaType, Request, get

        @contextlib.asynccontextmanager
        async def lifespan(_: Litestar) -> t.AsyncGenerator[None, None]:
            events.append('app started')
            yield
            events.append('app stopped')

        @get('/me', media_type=MediaType.TEXT, dependencies={'user': provide(auth, lxm=ROUTE_LXM)})
        async def me(user: str) -> str:
            return user

        @get('/open', media_type=MediaType.TEXT)
        async def show_open() -> str:
            return 'open'

        def create_middleware(app: t.Any) -> t.Any:
            async def read_body(scope: t.Any, receive: t.Any, send: t.Any) -> None:
                if scope['type'] == 'http':
                    await Request(scope, receive).body()
                await app(scope, receive, send)

            return read_body

        app = Litestar([me, show_open], lifespan=[lifespan], middleware=[create_middleware])
        mount_xrpc(app, server)
        return serve_asgi(app)
