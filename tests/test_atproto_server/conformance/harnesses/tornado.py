import contextlib
import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer

from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness
from tests.test_atproto_server.conformance.loop import serve_in_loop


class TornadoHarness(Harness):
    name = 'tornado'
    is_async = True
    features = frozenset(Feature) - {Feature.EARLY_READ}
    requires = ('tornado',)

    @te.override
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        return serve_in_loop(lambda: _listen([], server, mount, []))

    @te.override
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        return serve_in_loop(lambda: _listen(_create_routes(auth), server, '', events))


def _create_routes(auth: t.Any) -> t.List[t.Any]:
    from atproto_server.ext.tornado import require_auth
    from tornado.web import RequestHandler

    class CallerHandler(RequestHandler):
        @require_auth(auth, lxm=ROUTE_LXM)
        async def _show_caller(self, credentials: str) -> None:
            self.write(credentials)

        get = _show_caller

    class TextHandler(RequestHandler):
        def _show_text(self) -> None:
            self.write('open')

        get = _show_text

    return [('/me', CallerHandler), ('/open', TextHandler)]


def _log_nothing(handler: object) -> None:
    pass


@contextlib.asynccontextmanager
async def _listen(
    routes: t.List[t.Any], server: AnyServer, mount: str, events: t.List[str]
) -> t.AsyncGenerator[int, None]:
    from atproto_server.ext.tornado import mount_xrpc
    from tornado.httpserver import HTTPServer
    from tornado.netutil import bind_sockets
    from tornado.web import Application

    assert isinstance(server, AsyncXrpcServer)
    app = Application(routes, log_function=_log_nothing)
    mount_xrpc(app, server, root_path=mount)

    # Tornado has no hooks, so an application starts and stops everything around its listener
    events.append('app started')
    await server.startup()
    listener = HTTPServer(app)
    sockets = bind_sockets(0, '127.0.0.1')
    listener.add_sockets(sockets)
    try:
        yield sockets[0].getsockname()[1]
    finally:
        listener.stop()
        await listener.close_all_connections()
        await server.shutdown()
        events.append('app stopped')
