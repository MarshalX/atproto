import typing as t

import typing_extensions as te
from atproto_server import XrpcServer

from tests.test_atproto_server.conformance.harness import (
    ROUTE_LXM,
    WSGI_FEATURES,
    AnyServer,
    Feature,
    Harness,
    serve_wsgi,
)


class BottleHarness(Harness):
    name = 'bottle'
    is_async = False
    features = WSGI_FEATURES | {Feature.ROUTE_AUTH, Feature.EARLY_READ}
    requires = ('bottle', 'werkzeug')

    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        from atproto_server.ext.bottle import mount_xrpc
        from bottle import Bottle

        app = Bottle()
        mount_xrpc(app, server, subscriptions='skip')
        return serve_wsgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        from atproto_server.ext.bottle import mount_xrpc, require_auth
        from bottle import Bottle, request

        app = Bottle()

        def read_body() -> None:
            # Bottle decodes chunks itself and fails when the WSGI server has already done it
            if not request.chunked:
                t.cast('t.BinaryIO', request.body).read()

        @require_auth(auth, lxm=ROUTE_LXM)
        def me(user: str) -> str:
            return user

        def show_open() -> str:
            return 'open'

        app.add_hook('before_request', read_body)
        app.route('/me', 'GET', me)
        app.route('/open', 'GET', show_open)
        mount_xrpc(app, server)
        return serve_wsgi(app)
