import typing as t

from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import AnyServer, Feature, Harness, serve_asgi


class AsgiHarness(Harness):
    name = 'asgi'
    is_async = True
    # ordinary routes belong to a framework
    features = frozenset(Feature) - {Feature.ROUTE_AUTH, Feature.EARLY_READ}
    requires = ('uvicorn',)

    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        assert isinstance(server, AsyncXrpcServer)
        return serve_asgi(server.asgi(), mount)
