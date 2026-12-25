import typing as t

from atproto_server import XrpcServer

from tests.test_atproto_server.conformance.harness import WSGI_FEATURES, AnyServer, Feature, Harness, serve_wsgi


class WsgiHarness(Harness):
    name = 'wsgi'
    is_async = False
    features = WSGI_FEATURES | {Feature.UNTYPED_RESPONSE}
    requires = ('werkzeug',)

    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, XrpcServer)
        return serve_wsgi(server.wsgi(subscriptions='skip'), mount)
