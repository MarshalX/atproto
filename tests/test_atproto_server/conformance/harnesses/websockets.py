import asyncio
import contextlib
import threading
import typing as t

from tests.test_atproto_server.conformance.harness import AnyServer, Feature, Harness


class _WebsocketsHarness(Harness):
    """Subscriptions served by ``server.serve_subscriptions()``."""

    # the listener serves nothing but subscriptions
    features = frozenset({Feature.SHUTDOWN, Feature.WEBSOCKET, Feature.WEBSOCKET_REFUSAL})

    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        return _serve(server)


class SyncWebsocketsHarness(_WebsocketsHarness):
    name = 'websockets-sync'
    is_async = False


class AsyncWebsocketsHarness(_WebsocketsHarness):
    name = 'websockets-async'
    is_async = True


@contextlib.contextmanager
def _serve(server: AnyServer) -> t.Generator[str, None, None]:
    from atproto_server.ext.websockets import start_server

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()

    listener = start_server(server, '127.0.0.1', 0)
    try:
        running = asyncio.run_coroutine_threadsafe(listener.__aenter__(), loop).result(10)
        port = next(iter(running.sockets)).getsockname()[1]
        try:
            yield f'http://127.0.0.1:{port}'
        finally:
            asyncio.run_coroutine_threadsafe(listener.__aexit__(None, None, None), loop).result(10)
    finally:
        loop.call_soon_threadsafe(loop.stop)
        thread.join(10)
        loop.close()
