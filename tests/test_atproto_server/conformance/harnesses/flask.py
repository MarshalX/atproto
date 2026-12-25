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


class FlaskHarness(Harness):
    name = 'flask'
    is_async = False
    features = WSGI_FEATURES | {Feature.ROUTE_AUTH, Feature.EARLY_READ}
    requires = ('flask',)

    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        from atproto_server.ext.flask import mount_xrpc
        from flask import Flask

        app = Flask(__name__)
        mount_xrpc(app, server, subscriptions='skip')
        return serve_wsgi(app, mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        from atproto_server.ext.flask import mount_xrpc, require_auth
        from flask import Flask, request

        app = Flask(__name__)

        @app.before_request
        def read_body() -> None:
            request.get_data()

        @app.get('/me')
        @require_auth(auth, lxm=ROUTE_LXM)
        def me(user: str) -> str:
            return user

        @app.get('/open')
        def show_open() -> str:
            return 'open'

        mount_xrpc(app, server)
        return serve_wsgi(app)
