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


class PyramidHarness(Harness):
    name = 'pyramid'
    is_async = False
    features = WSGI_FEATURES | {Feature.ROUTE_AUTH, Feature.EARLY_READ}
    requires = ('pyramid', 'werkzeug')

    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        from atproto_server.ext.pyramid import mount_xrpc
        from pyramid.config import Configurator

        config = Configurator()
        mount_xrpc(config, server, subscriptions='skip')
        return serve_wsgi(config.make_wsgi_app(), mount)

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        from atproto_server.ext.pyramid import mount_xrpc, require_auth
        from pyramid.config import Configurator
        from pyramid.events import NewRequest
        from pyramid.request import Request
        from pyramid.response import Response

        @require_auth(auth, lxm=ROUTE_LXM)
        def me(_: Request, user: str) -> Response:
            return Response(user)

        def show_open(_: Request) -> Response:
            return Response('open')

        def read_body(event: t.Any) -> None:
            assert isinstance(event.request.body, bytes)

        config = Configurator()
        config.add_subscriber(read_body, NewRequest)
        config.add_route('me', '/me')
        config.add_view(me, route_name='me')
        config.add_route('open', '/open')
        config.add_view(show_open, route_name='open')
        mount_xrpc(config, server)
        return serve_wsgi(config.make_wsgi_app())
