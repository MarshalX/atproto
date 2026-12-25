"""What the conformance suite does not see of the adapters for frameworks with their own HTTP server."""

import asyncio
import contextlib
import gzip
import importlib
import socket
import sys
import threading
import time
import typing as t
from urllib.parse import urlsplit

import httpx
import pytest
import typing_extensions as te
from atproto_server import AsyncBodyStream, AsyncXrpcServer, Context, XrpcRequest, XrpcResponse
from atproto_server.auth import AsyncAuth
from websockets.exceptions import ConnectionClosed

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.harness import Harness, find_harnesses, serve_asgi
from tests.test_atproto_server.conformance.loop import serve_in_loop
from tests.test_atproto_server.conformance.test_application import answer_size_async
from tests.test_atproto_server.websocket_client import connect

if t.TYPE_CHECKING:
    from atproto_server.http import AsyncReadChunk

_MODULES: t.Final = ('aiohttp', 'tornado')
_CREDENTIALS: t.Final = {'authorization': f'Bearer {application.TOKEN}'}


@pytest.fixture(params=_MODULES)
def harness(request: pytest.FixtureRequest) -> Harness:
    pytest.importorskip(request.param)
    return next(harness for harness in find_harnesses() if harness.name == request.param)


@pytest.fixture
def server() -> AsyncXrpcServer[t.Any]:
    server = AsyncXrpcServer()

    async def upload(data: bytes, ctx: Context[str]) -> lexicons.UploadResponse:
        return lexicons.UploadResponse(size=len(data), sha256='')

    async def subscribe(ctx: Context[None]) -> t.AsyncIterator[lexicons.Notice]:
        yield lexicons.Notice(seq=1)
        await asyncio.Event().wait()

    server.add(lexicons.PROTECTED, upload, auth=application.AsyncTokenAuth())
    server.add(lexicons.SUBSCRIBE_JSON, subscribe)
    return server


@contextlib.contextmanager
def _connect(url: str) -> t.Generator[socket.socket, None, None]:
    address = urlsplit(url)
    assert address.hostname is not None
    assert address.port is not None
    with socket.create_connection((address.hostname, address.port), timeout=5) as connection:
        yield connection


def _get_message(harness: Harness, get_url: t.Callable[[t.Any], str]) -> t.Callable[..., t.Any]:
    adapter = importlib.import_module(f'atproto_server.ext.{harness.name}')

    async def ping(ctx: Context[None]) -> lexicons.PingResponse:
        try:
            return lexicons.PingResponse(message=get_url(adapter.get_request(ctx)))
        except TypeError:
            return lexicons.PingResponse(message='another framework')

    return ping


def test_handler_gets_the_request_of_the_framework(harness: Harness) -> None:
    server = AsyncXrpcServer()
    server.add(
        lexicons.PING, _get_message(harness, lambda request: str(getattr(request, 'uri', None) or request.path_qs))
    )
    with harness.serve(server, '') as url:
        response = httpx.get(f'{url}/xrpc/com.example.ping?a=1')
    with serve_asgi(server.asgi()) as url:
        other_response = httpx.get(f'{url}/xrpc/com.example.ping')

    assert response.json()['message'] == '/xrpc/com.example.ping?a=1'
    assert other_response.json()['message'] == 'another framework'


def test_connection_is_kept_alive(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    head = 'POST /xrpc/com.example.protected HTTP/1.1\r\nHost: localhost\r\nContent-Length: 1\r\n'
    request = f'{head}Authorization: Bearer {application.TOKEN}\r\n\r\na'.encode()

    with harness.serve(server, '') as url, _connect(url) as connection, connection.makefile('rb') as file:
        for _ in range(3):
            connection.sendall(b'GET /xrpc/_health HTTP/1.1\r\nHost: localhost\r\n\r\n' + request)
            for _ in range(2):
                assert file.readline().split()[1] == b'200'
                headers = [line.lower() for line in iter(file.readline, b'\r\n')]
                (length,) = [int(line.split()[1]) for line in headers if line.startswith(b'content-length')]
                assert b'connection: close\r\n' not in headers
                file.read(length)


def test_refusal_does_not_wait_for_the_body(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    with harness.serve(server, '') as url, _connect(url) as connection:
        connection.sendall(
            b'POST /xrpc/com.example.protected HTTP/1.1\r\nHost: localhost\r\nContent-Length: 100000\r\n\r\nabc'
        )
        with connection.makefile('rb') as file:
            assert file.readline().split()[1] == b'401'
            headers = [line.lower() for line in iter(file.readline, b'\r\n')]

    # aiohttp reads the rest for a while and closes the connection later
    assert harness.name == 'aiohttp' or b'connection: close\r\n' in headers


def test_handler_ends_with_an_incomplete_body(harness: Harness) -> None:
    is_ended = threading.Event()

    async def upload(data: AsyncBodyStream, ctx: Context[None]) -> lexicons.UploadResponse:
        try:
            return lexicons.UploadResponse(size=len(await data.read()), sha256='')
        finally:
            is_ended.set()

    server = AsyncXrpcServer()
    server.add(lexicons.UPLOAD_STREAM, upload, stream=True)
    with harness.serve(server, '') as url:
        with _connect(url) as connection:
            connection.sendall(
                b'POST /xrpc/com.example.uploadStream HTTP/1.1\r\nHost: localhost\r\nContent-Length: 10\r\n\r\nabc'
            )

        assert is_ended.wait(5)


def test_disconnect_is_not_the_end_of_a_body_of_a_route(harness: Harness) -> None:
    is_ended = threading.Event()
    sizes = []

    async def answer(request: XrpcRequest) -> XrpcResponse:
        try:
            response = await answer_size_async(request)
            sizes.append(response.body)
            return response
        finally:
            is_ended.set()

    server = AsyncXrpcServer()
    server.http_routes['/size'] = answer
    with harness.serve(server, '') as url:
        with _connect(url) as connection:
            connection.sendall(b'POST /size HTTP/1.1\r\nHost: localhost\r\nContent-Length: 10\r\n\r\nabc')

        assert is_ended.wait(5)

    assert sizes == []


def test_disconnect_closes_a_response_of_a_route(harness: Harness) -> None:
    is_closed = threading.Event()

    async def stream() -> t.AsyncIterator[bytes]:
        try:
            yield b'first'
            await asyncio.Event().wait()
        finally:
            is_closed.set()

    server = AsyncXrpcServer()
    server.http_routes['/stream'] = lambda _: XrpcResponse(body=stream())
    with harness.serve(server, '') as url:
        with _connect(url) as connection:
            connection.sendall(b'GET /stream HTTP/1.1\r\nHost: localhost\r\n\r\n')
            assert connection.recv(1000)

        assert is_closed.wait(5)


def test_body_is_closed_when_the_framework_refuses_a_header(harness: Harness) -> None:
    is_closed = threading.Event()

    class Body(t.AsyncIterator[bytes]):
        async def __anext__(self) -> bytes:
            raise StopAsyncIteration

        async def aclose(self) -> None:
            is_closed.set()

    server = AsyncXrpcServer()
    # the server lets the space pass, and new versions of Tornado do not
    server.http_routes['/stream'] = lambda _: XrpcResponse(body=Body(), headers={'x-name': ' value'})
    with harness.serve(server, '') as url:
        httpx.get(f'{url}/stream')
        assert is_closed.wait(5)


def test_line_break_is_a_part_of_a_path(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    server.http_routes['/hook'] = lambda _: XrpcResponse()
    with harness.serve(server, '') as url:
        statuses = [httpx.get(f'{url}/{path}').status_code for path in ('xrpc/_health%0A', 'hook%0A')]

    assert statuses == [400, 404]


@pytest.mark.parametrize('has_route', [False, True])
def test_second_server_is_refused(
    harness: Harness, server: AsyncXrpcServer[t.Any], monkeypatch: pytest.MonkeyPatch, has_route: bool
) -> None:
    if has_route:
        server.http_routes['/hook'] = lambda _: XrpcResponse()

    adapter = importlib.import_module(f'atproto_server.ext.{harness.name}')
    mount_xrpc = adapter.mount_xrpc

    def mount_twice(app: t.Any, *args: t.Any, **kwargs: t.Any) -> None:
        mount_xrpc(app, *args, **kwargs)
        mount_xrpc(app, AsyncXrpcServer())

    monkeypatch.setattr(adapter, 'mount_xrpc', mount_twice)
    with pytest.raises(RuntimeError, match='already'), harness.serve(server, ''):
        pass


def test_handler_is_cancelled_with_its_request(harness: Harness) -> None:
    is_started, is_ended = threading.Event(), threading.Event()

    async def wait(_: XrpcRequest) -> XrpcResponse:
        is_started.set()
        try:
            await asyncio.Event().wait()
        finally:
            is_ended.set()
        return XrpcResponse()

    server = AsyncXrpcServer()
    server.http_routes['/wait'] = wait
    with harness.serve(server, '') as url:
        with _connect(url) as connection:
            connection.sendall(b'GET /wait HTTP/1.1\r\nHost: localhost\r\n\r\n')
            assert is_started.wait(5)

        assert is_ended.wait(5)


def test_stream_in_a_thread_learns_that_the_client_left(harness: Harness) -> None:
    is_started, is_ended = threading.Event(), threading.Event()

    def stream(request: XrpcRequest) -> t.Iterator[bytes]:
        yield b'a'
        is_started.set()
        for _ in range(500):
            if request.cancelled:
                is_ended.set()
                return
            time.sleep(0.01)

    server = AsyncXrpcServer()
    server.http_routes['/stream'] = lambda request: XrpcResponse(body=stream(request))
    with harness.serve(server, '') as url:
        with _connect(url) as connection:
            connection.sendall(b'GET /stream HTTP/1.1\r\nHost: localhost\r\n\r\n')
            assert is_started.wait(5)

        assert is_ended.wait(5)


@pytest.mark.parametrize('is_connected', [True, False])
def test_stream_that_never_waits_leaves_time_for_others(harness: Harness, is_connected: bool) -> None:
    is_started, is_over = threading.Event(), threading.Event()

    async def stream() -> t.AsyncIterator[bytes]:
        while not is_over.is_set():
            is_started.set()
            yield b'a'

    async def ping(ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message='')

    server = AsyncXrpcServer()
    server.add(lexicons.PING, ping)
    server.http_routes['/stream'] = lambda _: XrpcResponse(body=stream())
    with harness.serve(server, '') as url, _connect(url) as connection:
        reader = threading.Thread(target=_read_until_the_end, args=(connection,), daemon=True)
        connection.sendall(b'GET /stream HTTP/1.1\r\nHost: localhost\r\n\r\n')
        assert is_started.wait(5)
        if is_connected:
            reader.start()
        else:
            connection.close()
        try:
            assert httpx.get(f'{url}/xrpc/com.example.ping', timeout=5).status_code == 200
        finally:
            is_over.set()


def _read_until_the_end(connection: socket.socket) -> None:
    with contextlib.suppress(OSError):
        while connection.recv(65536):
            pass


def test_subscription_that_never_waits_leaves_time_for_others(harness: Harness) -> None:
    is_over = threading.Event()

    async def subscribe(ctx: Context[None]) -> t.AsyncIterator[lexicons.Notice]:
        while not is_over.is_set():
            yield lexicons.Notice(seq=1)

    async def ping(ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message='')

    server = AsyncXrpcServer()
    server.add(lexicons.PING, ping)
    server.add(lexicons.SUBSCRIBE_JSON, subscribe)
    with harness.serve(server, '') as url:
        try:
            with connect(f'{url.replace("http", "ws", 1)}/xrpc/com.example.subscribeJson') as connection:
                connection.recv(timeout=5)
                assert httpx.get(f'{url}/xrpc/com.example.ping', timeout=5).status_code == 200
                connection.socket.close()

            assert httpx.get(f'{url}/xrpc/com.example.ping', timeout=5).status_code == 200
        finally:
            is_over.set()


def test_head_of_a_stream_has_no_length(harness: Harness) -> None:
    async def download(params: t.Any, ctx: Context[None]) -> t.AsyncIterator[bytes]:
        yield b'{}'

    server = AsyncXrpcServer()
    server.add(lexicons.DOWNLOAD, download)
    with harness.serve(server, '') as url:
        response = httpx.head(f'{url}/xrpc/com.example.download?kind=a')

    assert (response.status_code, response.content) == (200, b'')
    assert 'content-length' not in response.headers


def test_malformed_chunk_is_not_accepted(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    head = 'POST /xrpc/com.example.protected HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\n'
    with harness.serve(server, '') as url, _connect(url) as connection:
        connection.sendall(f'{head}Authorization: Bearer {application.TOKEN}\r\n\r\n1\r\na\r\nzz\r\n'.encode())
        answer = connection.recv(65536)

    assert b' 200 ' not in answer


def test_long_message_of_the_client_is_not_read(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    with (
        harness.serve(server, '') as url,
        connect(f'{url.replace("http", "ws", 1)}/xrpc/com.example.subscribeJson') as connection,
    ):
        connection.recv(timeout=5)
        with contextlib.suppress(ConnectionClosed):
            connection.send(b'a' * 100_000)
        with pytest.raises(ConnectionClosed):
            connection.recv(timeout=5)

    # Tornado resets the connection after its close frame, which may get lost
    assert connection.close_code in (1009, 1006)


def test_subscription_is_open_to_other_origins(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    with (
        harness.serve(server, '') as url,
        connect(
            f'{url.replace("http", "ws", 1)}/xrpc/com.example.subscribeJson',
            additional_headers={'Origin': 'https://app.example.com', 'Sec-Fetch-Site': 'cross-site'},
        ) as connection,
    ):
        assert '"seq":1' in str(connection.recv(timeout=5))


def test_malformed_handshake(harness: Harness, server: AsyncXrpcServer[t.Any]) -> None:
    with harness.serve(server, '') as url:
        response = httpx.get(
            f'{url}/xrpc/com.example.subscribeJson',
            headers={'Upgrade': 'websocket', 'Connection': 'Upgrade', 'Sec-WebSocket-Version': '13'},
        )

    assert response.status_code == 400


class _BodyReadingAuth(AsyncAuth[str]):
    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return repr(await t.cast('AsyncReadChunk', request.read_chunk)())


@contextlib.asynccontextmanager
async def _listen_with_aiohttp_route() -> t.AsyncGenerator[int, None]:
    from aiohttp import web
    from atproto_server.ext.aiohttp import require_auth

    @require_auth(_BodyReadingAuth())
    async def show(request: web.Request, seen: str) -> web.Response:
        return web.Response(text=f'{seen} {await request.text()}')

    app = web.Application()
    app.router.add_post('/show', show)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, '127.0.0.1', 0).start()
    yield runner.addresses[0][1]
    await runner.cleanup()


@contextlib.asynccontextmanager
async def _listen_with_tornado_route() -> t.AsyncGenerator[int, None]:
    from atproto_server.ext.tornado import require_auth
    from tornado.httpserver import HTTPServer
    from tornado.netutil import bind_sockets
    from tornado.web import Application, RequestHandler

    class ShowHandler(RequestHandler):
        @require_auth(_BodyReadingAuth())
        async def _show(self, seen: str) -> None:
            self.write(f'{seen} {self.request.body.decode()}')

        post = _show

    listener = HTTPServer(Application([('/show', ShowHandler)]))
    sockets = bind_sockets(0, '127.0.0.1')
    listener.add_sockets(sockets)
    yield sockets[0].getsockname()[1]
    listener.stop()
    await listener.close_all_connections()


@pytest.mark.parametrize(
    ('module', 'listen'), [('aiohttp', _listen_with_aiohttp_route), ('tornado', _listen_with_tornado_route)]
)
def test_authentication_leaves_the_body_to_the_route(
    module: str, listen: t.Callable[[], t.AsyncContextManager[int]]
) -> None:
    pytest.importorskip(module)

    with serve_in_loop(listen) as url:
        assert httpx.post(f'{url}/show', content=b'body').text == "b'' body"


@pytest.mark.parametrize('module', _MODULES)
def test_missing_framework(module: str, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(sys.modules):
        if name.partition('.')[0] == module or name == f'atproto_server.ext.{module}':
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, module, None)

    with pytest.raises(ModuleNotFoundError, match=f'pip install {module}'):
        importlib.import_module(f'atproto_server.ext.{module}')


@contextlib.asynccontextmanager
async def _listen_with_tornado(server: AsyncXrpcServer[t.Any], **options: t.Any) -> t.AsyncGenerator[int, None]:
    from atproto_server.ext.tornado import mount_xrpc
    from tornado.httpserver import HTTPServer
    from tornado.netutil import bind_sockets
    from tornado.web import Application

    app = Application(xsrf_cookies=True, cross_origin_protection=True)
    mount_xrpc(app, server)
    listener = HTTPServer(app, **options)
    sockets = bind_sockets(0, '127.0.0.1')
    listener.add_sockets(sockets)
    yield sockets[0].getsockname()[1]
    listener.stop()
    await listener.close_all_connections()


def test_tornado_leaves_checks_to_the_server(server: AsyncXrpcServer[t.Any]) -> None:
    pytest.importorskip('tornado')
    server.http_routes['/hook'] = lambda _: XrpcResponse(body=b'done')

    with serve_in_loop(lambda: _listen_with_tornado(server, max_body_size=10)) as url:
        headers = {**_CREDENTIALS, 'Origin': 'https://app.example.com', 'Sec-Fetch-Site': 'cross-site'}
        response = httpx.post(f'{url}/xrpc/com.example.protected', content=b'a' * 100, headers=headers)
        hook_response = httpx.post(f'{url}/hook', headers=headers)
        cached_response = httpx.get(f'{url}/hook')

    assert response.json()['size'] == 100
    assert hook_response.status_code == 200
    assert 'etag' not in cached_response.headers


def test_tornado_decompresses_a_body(server: AsyncXrpcServer[t.Any]) -> None:
    pytest.importorskip('tornado')

    with serve_in_loop(lambda: _listen_with_tornado(server, decompress_request=True)) as url:
        response = httpx.post(
            f'{url}/xrpc/com.example.protected',
            content=gzip.compress(b'a' * 100),
            headers={**_CREDENTIALS, 'Content-Encoding': 'gzip'},
        )

    assert response.json()['size'] == 100


@contextlib.asynccontextmanager
async def _listen_with_partial_reader(server: AsyncXrpcServer[t.Any]) -> t.AsyncGenerator[int, None]:
    from aiohttp import web
    from atproto_server.ext.aiohttp import mount_xrpc

    @web.middleware
    async def read_some(
        request: web.Request, handler: t.Callable[[web.Request], t.Awaitable[web.StreamResponse]]
    ) -> web.StreamResponse:
        await request.content.read(int(request.query['size']))
        return await handler(request)

    app = web.Application(middlewares=[read_some])
    mount_xrpc(app, server)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, '127.0.0.1', 0).start()
    yield runner.addresses[0][1]
    await runner.cleanup()


@pytest.mark.parametrize('size', [3, 10])
def test_body_lost_in_an_aiohttp_middleware_is_an_error(server: AsyncXrpcServer[t.Any], size: int) -> None:
    pytest.importorskip('aiohttp')

    with serve_in_loop(lambda: _listen_with_partial_reader(server)) as url:
        response = httpx.post(
            f'{url}/xrpc/com.example.protected?size={size}', content=iter([b'a' * 10]), headers=_CREDENTIALS
        )

    assert response.status_code == 500


@contextlib.asynccontextmanager
async def _listen_with_aiohttp_classes() -> t.AsyncGenerator[int, None]:
    from aiohttp import web
    from atproto_server.ext.aiohttp import require_auth

    class View(web.View):
        @require_auth(application.AsyncTokenAuth())
        async def get(self, user: str) -> web.Response:
            return web.Response(text=f'{self.request.path} {user}')

    class Notes:
        prefix = 'mine'

        @require_auth(application.AsyncTokenAuth())
        async def show(self, request: web.Request, user: str) -> web.Response:
            return web.Response(text=f'{self.prefix} {request.path} {user}')

    app = web.Application()
    app.router.add_view('/view', View)
    app.router.add_get('/notes', Notes().show)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, '127.0.0.1', 0).start()
    yield runner.addresses[0][1]
    await runner.cleanup()


@pytest.mark.parametrize(('path', 'prefix'), [('/view', ''), ('/notes', 'mine ')])
def test_guarded_method_of_an_aiohttp_class(path: str, prefix: str) -> None:
    pytest.importorskip('aiohttp')

    with serve_in_loop(_listen_with_aiohttp_classes) as url:
        assert httpx.get(f'{url}{path}', headers=_CREDENTIALS).text == f'{prefix}{path} {application.DID}'
        assert httpx.get(f'{url}{path}').status_code == 401
