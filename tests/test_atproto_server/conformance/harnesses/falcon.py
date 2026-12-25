import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, XrpcServer

from tests.test_atproto_server.conformance.harness import (
    ROUTE_LXM,
    WSGI_FEATURES,
    AnyServer,
    Feature,
    Harness,
    serve_asgi,
    serve_wsgi,
)


class FalconHarness(Harness):
    name = 'falcon'
    is_async = False
    # Falcon does not keep a body, and gives its default type to a response without one
    features = WSGI_FEATURES | {Feature.ROUTE_AUTH}
    requires = ('falcon', 'werkzeug')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        import falcon
        from atproto_server.ext.falcon import mount_xrpc

        app = falcon.App()
        mount_xrpc(app, server, subscriptions='skip')
        return serve_wsgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        import falcon
        from atproto_server.ext.falcon import mount_xrpc, require_auth

        class Me:
            @require_auth(auth, lxm=ROUTE_LXM)
            def on_get(self, req: falcon.Request, resp: falcon.Response, user: str) -> None:
                resp.text = user

        class Open:
            def on_get(self, req: falcon.Request, resp: falcon.Response) -> None:
                resp.text = 'open'

        app = falcon.App()
        app.add_route('/me', Me())
        app.add_route('/open', Open())
        mount_xrpc(app, server, subscriptions='skip')
        return serve_wsgi(app)


class FalconAsgiHarness(Harness):
    name = 'falcon-asgi'
    is_async = True
    # Falcon does not remove the prefix from the path, and it can only close a refused handshake.
    # It does not keep a body, and gives its default type to a response without one
    features = frozenset(Feature) - {
        Feature.MOUNT,
        Feature.WEBSOCKET_REFUSAL,
        Feature.EARLY_READ,
        Feature.UNTYPED_RESPONSE,
    }
    requires = ('falcon', 'uvicorn')

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        import falcon.asgi
        from atproto_server.ext.falcon import mount_xrpc

        app = falcon.asgi.App()
        mount_xrpc(app, server)
        return serve_asgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        import falcon.asgi
        from atproto_server.ext.falcon import mount_xrpc, require_auth

        class Hooks:
            async def process_startup(self, scope: t.Any, event: t.Any) -> None:
                events.append('app started')

            async def process_shutdown(self, scope: t.Any, event: t.Any) -> None:
                events.append('app stopped')

        class Me:
            @require_auth(auth, lxm=ROUTE_LXM)
            async def on_get(self, req: falcon.asgi.Request, resp: falcon.asgi.Response, user: str) -> None:
                resp.text = user

        class Open:
            async def on_get(self, req: falcon.asgi.Request, resp: falcon.asgi.Response) -> None:
                resp.text = 'open'

        app = falcon.asgi.App(middleware=[Hooks()])
        app.add_route('/me', Me())
        app.add_route('/open', Open())
        mount_xrpc(app, server)
        return serve_asgi(app)
