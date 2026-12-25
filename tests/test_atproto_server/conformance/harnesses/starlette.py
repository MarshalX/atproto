import contextlib
import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, serve_asgi


class StarletteHarness(Harness):
    name = 'starlette'
    is_async = True
    features = frozenset(Feature)
    requires = ('starlette', 'uvicorn')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.starlette import mount_xrpc
        from starlette.applications import Starlette

        app = Starlette()
        mount_xrpc(app, server)
        return serve_asgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        from atproto_server.ext.starlette import mount_xrpc, require_auth
        from starlette.applications import Starlette
        from starlette.middleware.base import BaseHTTPMiddleware
        from starlette.requests import Request
        from starlette.responses import PlainTextResponse, Response
        from starlette.routing import Route

        @contextlib.asynccontextmanager
        async def lifespan(_: Starlette) -> t.AsyncGenerator[None, None]:
            events.append('app started')
            yield
            events.append('app stopped')

        @require_auth(auth, lxm=ROUTE_LXM)
        async def me(_: Request, user: str) -> PlainTextResponse:
            return PlainTextResponse(user)

        async def show_open(_: Request) -> PlainTextResponse:
            return PlainTextResponse('open')

        async def read_body(request: Request, call_next: t.Any) -> Response:
            await request.body()
            return t.cast('Response', await call_next(request))

        app = Starlette(routes=[Route('/me', me), Route('/open', show_open)], lifespan=lifespan)
        app.add_middleware(BaseHTTPMiddleware, dispatch=read_body)
        mount_xrpc(app, server)
        return serve_asgi(app)
