import contextlib
import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, serve_asgi


class FastApiHarness(Harness):
    name = 'fastapi'
    is_async = True
    features = frozenset(Feature)
    requires = ('fastapi', 'uvicorn')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.fastapi import mount_xrpc
        from fastapi import FastAPI

        app = FastAPI()
        mount_xrpc(app, server)
        return serve_asgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.fastapi import depends, mount_xrpc
        from fastapi import FastAPI, Request, Response
        from fastapi.responses import PlainTextResponse

        @contextlib.asynccontextmanager
        async def lifespan(_: FastAPI) -> t.AsyncGenerator[None, None]:
            events.append('app started')
            yield
            events.append('app stopped')

        app = FastAPI(lifespan=lifespan)
        user_dependency: str = depends(auth, lxm=ROUTE_LXM)

        @app.middleware('http')
        async def read_body(request: Request, call_next: t.Any) -> Response:
            await request.body()
            return t.cast('Response', await call_next(request))

        @app.get('/me', response_class=PlainTextResponse)
        async def me(user: str = user_dependency) -> str:
            return user

        @app.get('/open', response_class=PlainTextResponse)
        async def show_open() -> str:
            return 'open'

        mount_xrpc(app, server)
        return serve_asgi(app)
