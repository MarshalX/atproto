"""What the conformance suite does not see of the adapters for frameworks with ASGI."""

import asyncio
import importlib
import inspect
import queue
import socket
import sys
import typing as t
from urllib.parse import urlsplit

import httpx
import pytest
from atproto_server import AsyncXrpcServer, Context, XrpcRequest, XrpcResponse, XrpcServer

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.harness import Harness, find_harnesses, serve_asgi, serve_wsgi
from tests.test_atproto_server.conformance.test_application import (
    answer_size,
    answer_size_async,
    returning_size,
    returning_size_async,
)
from tests.test_atproto_server.helpers import returning
from tests.test_atproto_server.websocket_client import connect

_MODULES: t.Final = ('starlette', 'fastapi', 'litestar', 'quart', 'blacksheep', 'falcon', 'sanic')
_HARNESSES: t.Final = [harness for harness in find_harnesses() if harness.name.partition('-')[0] in _MODULES]


@pytest.fixture(params=_HARNESSES, ids=lambda harness: harness.name)
def harness(request: pytest.FixtureRequest) -> Harness:
    for module in request.param.requires:
        pytest.importorskip(module)

    return t.cast('Harness', request.param)


@pytest.fixture
def async_harness(harness: Harness) -> Harness:
    if not harness.is_async:
        pytest.skip('Has no subscriptions')

    return harness


def _import_adapter(harness: Harness) -> t.Any:
    return importlib.import_module(f'atproto_server.ext.{harness.name.partition("-")[0]}')


def _describe(request: t.Any) -> str:
    return f'{type(request).__module__.partition(".")[0]} {type(request).__name__} {request.url}'


def test_handler_gets_the_request_of_the_framework(harness: Harness) -> None:
    adapter = _import_adapter(harness)

    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message=_describe(adapter.get_request(ctx)))

    async def ping_async(ctx: Context[None]) -> lexicons.PingResponse:
        return ping(ctx)

    server = AsyncXrpcServer() if harness.is_async else XrpcServer()
    server.add(lexicons.PING, t.cast('t.Any', ping_async if harness.is_async else ping))
    with harness.serve(server, '') as url:
        message = httpx.get(f'{url}/xrpc/com.example.ping').json()['message']

    framework, name, request_url = message.split()
    assert framework == ('starlette' if harness.name == 'fastapi' else harness.name.partition('-')[0])
    assert name in ('Request', 'ASGIRequest')
    assert 'com.example.ping' in request_url


def test_subscription_gets_the_connection_of_the_framework(async_harness: Harness) -> None:
    adapter = _import_adapter(async_harness)
    get_websocket = getattr(adapter, 'get_websocket', None)

    async def subscribe(ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        if get_websocket is not None:
            with pytest.raises(TypeError):
                adapter.get_request(ctx)

        yield lexicons.Event(seq=1, text=_describe((get_websocket or adapter.get_request)(ctx)))

    server = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE_JSON, t.cast('t.Any', subscribe))
    with (
        async_harness.serve(server, '') as url,
        connect(f'{url.replace("http", "ws", 1)}/xrpc/com.example.subscribeJson', close_timeout=1) as socket,
    ):
        message = str(socket.recv(timeout=10))

    assert ('ebsocket' if async_harness.name == 'quart' else 'WebSocket' if get_websocket else 'Request') in message
    assert 'com.example.subscribeJson' in message


def test_response_that_fails_before_its_first_part_ends(harness: Harness) -> None:
    def stream() -> t.Iterator[bytes]:
        if harness:
            raise ValueError('Broken')
        yield b''

    async def stream_async() -> t.AsyncIterator[bytes]:
        for chunk in stream():
            yield chunk

    async def download(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[bytes]:
        return stream_async()

    server = AsyncXrpcServer() if harness.is_async else XrpcServer()
    server.add(lexicons.DOWNLOAD, t.cast('t.Any', download if harness.is_async else lambda params, ctx: stream()))
    with harness.serve(server, '') as url:
        try:
            status = httpx.get(f'{url}/xrpc/com.example.download?kind=a', timeout=5).status_code
        except (httpx.RemoteProtocolError, httpx.ReadError):
            status = 500

    assert status == 500


@pytest.mark.parametrize('name', ['falcon', 'falcon-asgi'])
@pytest.mark.parametrize('path', ['/xrpc/com.example.upload', '/size'])
def test_falcon_does_not_take_a_body_that_was_read_for_an_empty_one(name: str, path: str) -> None:
    falcon = pytest.importorskip('falcon')
    pytest.importorskip('falcon.asgi')
    from atproto_server.ext.falcon import mount_xrpc

    class Reader:
        def process_request(self, req: t.Any, resp: t.Any) -> None:
            req.bounded_stream.read()

        async def process_request_async(self, req: t.Any, resp: t.Any) -> None:
            await req.stream.read()

    is_async = name == 'falcon-asgi'
    server = AsyncXrpcServer() if is_async else XrpcServer()
    server.add(lexicons.UPLOAD, returning_size_async if is_async else returning_size)
    server.http_routes['/size'] = answer_size_async if is_async else answer_size
    app = (falcon.asgi.App if is_async else falcon.App)(middleware=[Reader()])
    mount_xrpc(app, t.cast('t.Any', server))

    with (serve_asgi if is_async else serve_wsgi)(app) as url:
        assert httpx.post(f'{url}{path}', content=b'abc', timeout=5).status_code == 500
        assert httpx.post(f'{url}{path}', content=b'', timeout=5).json()['size'] == 0


def _answer_login(path: str) -> XrpcResponse:
    response = XrpcResponse(body=path.encode())
    response.headers.add('set-cookie', 'first=1')
    response.headers.add('set-cookie', 'second=2')
    return response


class _Login:
    http_routes: t.Final[t.Dict[str, object]] = {'/login': None}

    def handle_http_route(self, path: str, _: XrpcRequest) -> XrpcResponse:
        return _answer_login(path)


class _AsyncLogin:
    http_routes: t.Final[t.Dict[str, object]] = {'/login': None}

    async def handle_http_route(self, path: str, _: XrpcRequest) -> XrpcResponse:
        return _answer_login(path)


def test_login_can_be_mounted_before_the_server(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _import_adapter(harness)
    mount_xrpc = adapter.mount_xrpc

    def mount_both(app: t.Any, *args: t.Any, **kwargs: t.Any) -> None:
        adapter.mount_oauth(app, _AsyncLogin() if harness.is_async else _Login())
        mount_xrpc(app, *args, **kwargs)

    monkeypatch.setattr(adapter, 'mount_xrpc', mount_both)
    server = AsyncXrpcServer() if harness.is_async else XrpcServer()
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='pong')))
    with harness.serve(server, '') as url:
        login = httpx.get(f'{url}/login')
        ping = httpx.get(f'{url}/xrpc/com.example.ping')

    assert login.text == '/login'
    assert login.headers.get_list('set-cookie') == ['first=1', 'second=2']
    assert ping.json() == {'message': 'pong'}


def test_another_framework_serves_the_method(harness: Harness) -> None:
    adapter = _import_adapter(harness)
    errors: t.List[Exception] = []

    async def ping(ctx: Context[None]) -> lexicons.PingResponse:
        for name in ('get_request', 'get_websocket'):
            if not hasattr(adapter, name):
                continue
            try:
                getattr(adapter, name)(ctx)
            except TypeError as e:
                errors.append(e)

        return lexicons.PingResponse(message='')

    server = AsyncXrpcServer()
    server.add(lexicons.PING, t.cast('t.Any', ping))
    with serve_asgi(server.asgi()) as url:
        assert httpx.get(f'{url}/xrpc/com.example.ping').status_code == 200

    # a bare ASGI server gives a scope, which is enough for adapters that build the request of it
    assert len(errors) == (1 if hasattr(adapter, 'get_websocket') else 0) or harness.name.startswith(
        ('quart', 'falcon', 'sanic')
    )


@pytest.mark.parametrize('module', _MODULES)
def test_missing_framework(module: str, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(sys.modules):
        if name.partition('.')[0] == module or name == f'atproto_server.ext.{module}':
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, module, None)

    with pytest.raises(ModuleNotFoundError, match=f'pip install {module}'):
        importlib.import_module(f'atproto_server.ext.{module}')


def test_fastapi_guard_works_without_a_server() -> None:
    pytest.importorskip('fastapi')
    from atproto_server.ext.fastapi import depends
    from fastapi import FastAPI

    app = FastAPI()
    user_dependency: str = depends(application.TokenAuth())

    @app.get('/me')
    async def me(user: str = user_dependency) -> str:
        return user

    with serve_asgi(app) as url:
        refused = httpx.get(f'{url}/me')
        accepted = httpx.get(f'{url}/me', headers={'authorization': f'Bearer {application.TOKEN}'})

    assert accepted.json() == application.DID
    assert (refused.status_code, refused.headers['www-authenticate']) == (401, 'Bearer')
    assert refused.json()['detail'] == {'error': 'AuthenticationRequired', 'message': 'Authentication required'}


def test_litestar_guard_works_without_a_server() -> None:
    pytest.importorskip('litestar')
    from atproto_server.ext.litestar import provide
    from litestar import Litestar, get

    @get('/me', dependencies={'user': provide(application.TokenAuth())}, media_type='text/plain')
    async def me(user: str) -> str:
        return user

    with serve_asgi(Litestar([me])) as url:
        refused = httpx.get(f'{url}/me')
        accepted = httpx.get(f'{url}/me', headers={'authorization': f'Bearer {application.TOKEN}'})

    assert accepted.text == application.DID
    assert (refused.status_code, refused.headers['www-authenticate']) == (401, 'Bearer')
    assert refused.json()['extra'] == {'error': 'AuthenticationRequired'}


def test_falcon_application_and_server_must_be_of_one_kind() -> None:
    falcon = pytest.importorskip('falcon')
    pytest.importorskip('falcon.asgi')
    from atproto_server.ext.falcon import mount_oauth, mount_xrpc

    for app, server in ((falcon.App(), AsyncXrpcServer()), (falcon.asgi.App(), XrpcServer())):
        with pytest.raises(TypeError, match='needs falcon'):
            mount_xrpc(app, t.cast('t.Any', server))

    for app, login in ((falcon.App(), _AsyncLogin()), (falcon.asgi.App(), _Login())):
        with pytest.raises(TypeError, match='needs falcon'):
            mount_oauth(app, t.cast('t.Any', login))


def test_falcon_synchronous_responder_needs_synchronous_auth() -> None:
    pytest.importorskip('falcon')
    from atproto_server.ext.falcon import require_auth

    def on_get(resource: object, req: t.Any, resp: t.Any, user: str) -> None: ...

    with pytest.raises(TypeError, match='synchronous'):
        require_auth(application.AsyncTokenAuth())(on_get)


@pytest.fixture
def events() -> 'queue.Queue[str]':
    return queue.Queue()


def _create_server(harness: Harness) -> t.Any:
    return AsyncXrpcServer() if harness.is_async else XrpcServer()


def _connect_to(url: str) -> socket.socket:
    address = urlsplit(url)
    assert address.hostname is not None
    assert address.port is not None
    return socket.create_connection((address.hostname, address.port), timeout=10)


def test_disconnect_is_not_the_end_of_a_body_of_a_route(harness: Harness, events: 'queue.Queue[str]') -> None:
    async def answer_async(request: XrpcRequest) -> XrpcResponse:
        try:
            response = await answer_size_async(request)
        except BaseException:
            events.put('broken')
            raise

        events.put('complete')
        return response

    def answer(request: XrpcRequest) -> XrpcResponse:
        try:
            response = answer_size(request)
        except BaseException:
            events.put('broken')
            raise

        events.put('complete')
        return response

    server = _create_server(harness)
    server.http_routes['/size'] = answer_async if harness.is_async else answer
    with harness.serve(server, '') as url:
        with _connect_to(url) as connection:
            connection.sendall(b'POST /size HTTP/1.1\r\nHost: localhost\r\nContent-Length: 10\r\n\r\nabc')

        assert events.get(timeout=10) == 'broken'


def test_disconnect_closes_a_response_of_a_route(harness: Harness, events: 'queue.Queue[str]') -> None:
    if harness.name in ('blacksheep', 'falcon'):
        pytest.skip('BlackSheep gets the whole response, and WSGI is seen by the conformance suite')

    async def stream() -> t.AsyncIterator[bytes]:
        try:
            yield b'first'
            await asyncio.sleep(60)
        finally:
            events.put('closed')

    async def answer(_: XrpcRequest) -> XrpcResponse:
        return XrpcResponse(body=stream())

    server = _create_server(harness)
    server.http_routes['/stream'] = answer
    with harness.serve(server, '') as url:
        with _connect_to(url) as connection:
            connection.sendall(b'GET /stream HTTP/1.1\r\nHost: localhost\r\n\r\n')
            assert connection.recv(1000)

        assert events.get(timeout=10) == 'closed'


def test_line_break_is_a_part_of_a_path(harness: Harness) -> None:
    server = _create_server(harness)
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='pong')))
    server.http_routes['/size'] = answer_size_async if harness.is_async else answer_size
    with harness.serve(server, '') as url:
        statuses = [httpx.get(f'{url}/{path}').status_code for path in ('xrpc/com.example.ping%0A', 'size%0A')]

    assert statuses == [400, 404]


def test_second_server_is_refused(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _import_adapter(harness)
    mount_xrpc = adapter.mount_xrpc

    def mount_twice(app: t.Any, *args: t.Any, **kwargs: t.Any) -> None:
        mount_xrpc(app, *args, **kwargs)
        mount_xrpc(app, _create_server(harness))

    monkeypatch.setattr(adapter, 'mount_xrpc', mount_twice)
    with pytest.raises(Exception, match=r'already|(?i:duplicate)'), harness.serve(_create_server(harness), ''):
        pass


@pytest.mark.parametrize('name', ['starlette', 'litestar', 'quart', 'blacksheep'])
def test_failure_of_a_later_hook_shuts_the_server_down(name: str) -> None:
    framework = pytest.importorskip(name)
    adapter = importlib.import_module(f'atproto_server.ext.{name}')
    events: t.List[str] = []
    server = AsyncXrpcServer()

    @server.lifespan
    async def run() -> t.AsyncIterator[None]:
        yield
        events.append('stopped')

    async def fail(*_: object) -> None:
        raise RuntimeError('No database')

    if name == 'starlette':
        app = importlib.import_module('starlette.applications').Starlette(lifespan=_FailingContext)
        adapter.mount_xrpc(app, server)
    elif name == 'litestar':
        app = framework.Litestar()
        adapter.mount_xrpc(app, server)
        app.on_startup.append(fail)
    elif name == 'quart':
        app = framework.Quart(__name__)
        adapter.mount_xrpc(app, server)
        app.before_serving(fail)
    else:
        app = framework.Application()
        adapter.mount_xrpc(app, server)
        app.on_start += fail

    async def start() -> None:
        sent: asyncio.Queue[str] = asyncio.Queue()
        receive = _give([{'type': 'lifespan.startup'}])

        async def send(message: t.Any) -> None:
            await sent.put(message['type'])

        lifespan = asyncio.ensure_future(app({'type': 'lifespan', 'asgi': {'version': '3.0'}}, receive, send))
        assert await asyncio.wait_for(sent.get(), 10) == 'lifespan.startup.failed'
        # the end of the loop would finish lifespans too
        assert events == ['stopped']

        lifespan.cancel()
        await asyncio.gather(lifespan, return_exceptions=True)

    asyncio.run(start())


class _FailingContext:
    def __init__(self, _: object) -> None: ...

    async def __aenter__(self) -> None:
        raise RuntimeError('No database')

    async def __aexit__(self, *_: object) -> None: ...


def _give(messages: t.List[t.Any]) -> t.Callable[[], t.Awaitable[t.Any]]:
    async def receive() -> t.Any:
        if not messages:
            await asyncio.sleep(60)

        return messages.pop(0)

    return receive


@pytest.mark.parametrize('name', ['starlette', 'fastapi'])
def test_body_limit_of_starlette_is_answered_by_starlette(name: str) -> None:
    pytest.importorskip(name)
    from starlette.applications import Starlette

    if 'max_body_size' not in inspect.signature(Starlette).parameters:
        pytest.skip('This version has no limit')

    module = importlib.import_module('fastapi' if name == 'fastapi' else 'starlette.applications')
    app = getattr(module, 'FastAPI' if name == 'fastapi' else 'Starlette')(max_body_size=1_000)
    server = AsyncXrpcServer()
    server.add(lexicons.UPLOAD, returning_size_async)
    importlib.import_module(f'atproto_server.ext.{name}').mount_xrpc(app, server)

    with serve_asgi(app) as url:
        upload = f'{url}/xrpc/com.example.upload'
        assert httpx.post(upload, content=iter([b'a' * 600] * 2)).status_code == 413
        assert httpx.post(upload, content=iter([b'a' * 600])).json()['size'] == 600


def test_litestar_protection_of_forms_and_routes_skips_the_server() -> None:
    pytest.importorskip('litestar')
    from atproto_server.ext.litestar import mount_oauth, mount_xrpc
    from litestar import Litestar
    from litestar.config.csrf import CSRFConfig
    from litestar.exceptions import NotAuthorizedException
    from litestar.middleware import AbstractAuthenticationMiddleware, AuthenticationResult
    from litestar.middleware.base import DefineMiddleware

    class Refusing(AbstractAuthenticationMiddleware):
        async def authenticate_request(self, connection: t.Any) -> AuthenticationResult:
            raise NotAuthorizedException

    def create_app(**kwargs: t.Any) -> Litestar:
        app = Litestar(**kwargs)
        server = AsyncXrpcServer()
        server.add(lexicons.UPLOAD, returning_size_async)
        mount_xrpc(app, server)
        mount_oauth(app, t.cast('t.Any', _AsyncLogin()))
        return app

    with serve_asgi(create_app(csrf_config=CSRFConfig(secret='x' * 32))) as url:
        assert httpx.post(f'{url}/xrpc/com.example.upload', content=b'abc').status_code == 200
        assert httpx.post(f'{url}/login', content=b'handle=alice').text == '/login'

    with serve_asgi(create_app(middleware=[DefineMiddleware(Refusing)])) as url:
        assert httpx.post(f'{url}/xrpc/com.example.upload', content=b'abc').status_code == 200
        assert httpx.get(f'{url}/login').status_code == 401


def test_quart_session_and_body_in_a_method() -> None:
    quart = pytest.importorskip('quart')
    from atproto_server.ext.quart import get_request, mount_xrpc

    async def ping(ctx: Context[None]) -> lexicons.PingResponse:
        quart.session['visits'] = quart.session.get('visits', 0) + 1
        body = await asyncio.wait_for(get_request(ctx).get_data(), 5)
        return lexicons.PingResponse(message=f'{quart.session["visits"]} {body!r}')

    app = quart.Quart(__name__)
    app.secret_key = 'key'  # noqa: S105
    server = AsyncXrpcServer()
    server.add(lexicons.PING, ping)
    mount_xrpc(app, server)

    with serve_asgi(app) as url, httpx.Client(base_url=url) as client:
        messages = [client.get('/xrpc/com.example.ping').json()['message'] for _ in range(2)]

    assert messages == ["1 b''", "2 b''"]


def test_falcon_request_that_is_cancelled_ends_the_handler() -> None:
    pytest.importorskip('falcon.asgi')
    from atproto_server.ext.falcon import mount_xrpc
    from falcon.asgi import App

    async def call() -> t.List[str]:
        started = asyncio.Event()
        events: t.List[str] = []

        async def wait(ctx: Context[None]) -> lexicons.PingResponse:
            started.set()
            try:
                await asyncio.sleep(60)
            finally:
                events.append('ended')

            return lexicons.PingResponse(message='')

        async def send(_: t.Any) -> None: ...

        app: t.Any = App()
        server = AsyncXrpcServer()
        server.add(lexicons.WAIT, wait)
        mount_xrpc(app, server)
        scope: t.Dict[str, t.Any] = {
            'type': 'http',
            'asgi': {'version': '3.0'},
            'http_version': '1.1',
            'method': 'GET',
            'path': '/xrpc/com.example.wait',
            'query_string': b'',
            'headers': [],
        }
        receive = _give([{'type': 'http.request', 'body': b'', 'more_body': False}])
        request = asyncio.ensure_future(app(scope, receive, send))
        await asyncio.wait_for(started.wait(), 5)
        request.cancel()
        await asyncio.gather(request, return_exceptions=True)
        return list(events)

    assert asyncio.run(call()) == ['ended']


@pytest.mark.parametrize('is_chunked', [False, True])
@pytest.mark.parametrize('size', [4, 10])
def test_body_that_falcon_middleware_has_read_is_not_taken_for_a_short_one(size: int, is_chunked: bool) -> None:
    falcon = pytest.importorskip('falcon')
    from atproto_server.ext.falcon import mount_xrpc

    class Reader:
        def process_request(self, req: t.Any, resp: t.Any) -> None:
            (req.stream if is_chunked else req.bounded_stream).read(size)

    server = XrpcServer()
    server.add(lexicons.UPLOAD, returning_size)
    app = falcon.App(middleware=[Reader()])
    mount_xrpc(app, server)
    with serve_wsgi(app) as url:
        content = iter([b'a' * 10]) if is_chunked else b'a' * 10
        assert httpx.post(f'{url}/xrpc/com.example.upload', content=content, timeout=5).status_code == 500


@pytest.mark.parametrize('kind', ['sanic', 'sanic-asgi'])
def test_response_middleware_of_sanic(kind: str) -> None:
    pytest.importorskip('sanic')
    from tests.test_atproto_server.conformance.harnesses import sanic as harnesses

    app = harnesses._create_app(_create_ping_server())

    async def add_header(_: object, response: t.Any) -> None:
        response.headers['x-app'] = 'a'

    app.on_response(add_header)
    harness = harnesses.SanicHarness() if kind == 'sanic' else harnesses.SanicAsgiHarness()
    with harness._run(app) as url:
        response = httpx.get(f'{url}/xrpc/com.example.ping')

    assert response.json() == {'message': 'pong'}
    assert response.headers['content-type'] == 'application/json'
    assert response.headers.get('x-app') == ('a' if kind == 'sanic' else None)


def _create_ping_server() -> AsyncXrpcServer:
    server = AsyncXrpcServer()
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='pong')))
    return server


def test_blacksheep_closes_a_response_of_a_route_that_fails() -> None:
    blacksheep = pytest.importorskip('blacksheep')
    from atproto_server.ext.blacksheep import mount_xrpc

    events: t.List[str] = []

    class Source(t.AsyncIterator[bytes]):
        async def __anext__(self) -> bytes:
            events.append('part')
            if len(events) > 1:
                raise RuntimeError
            return b'part'

        async def aclose(self) -> None:
            events.append('closed')

    server = AsyncXrpcServer()
    server.http_routes['/route'] = lambda _: XrpcResponse(body=Source())
    app = blacksheep.Application(router=blacksheep.Router())
    mount_xrpc(app, server)
    with serve_asgi(app) as url:
        assert httpx.get(f'{url}/route').status_code == 500

    assert events == ['part', 'part', 'closed']


@pytest.mark.asyncio
async def test_sanic_response_that_does_not_start_is_closed() -> None:
    pytest.importorskip('sanic')
    from atproto_server.ext.sanic import _send_response

    events: t.List[str] = []

    class Source(t.AsyncIterator[bytes]):
        async def __anext__(self) -> bytes:
            return b'part'

        async def aclose(self) -> None:
            events.append('closed')

    class Request:
        async def respond(self, **_: object) -> None:
            raise ConnectionResetError

    with pytest.raises(ConnectionResetError):
        await _send_response(t.cast('t.Any', Request()), XrpcResponse(body=Source()))

    assert events == ['closed']


@pytest.mark.parametrize('size', [0, 2, 3, 4, 7, -1])
def test_body_that_falcon_middleware_has_read_in_part_is_complete_or_refused(size: int) -> None:
    pytest.importorskip('falcon.asgi')
    import falcon.asgi
    from atproto_server.ext.falcon import mount_xrpc

    class Reader:
        async def process_request(self, req: t.Any, resp: t.Any) -> None:
            await req.stream.read(size)

    async def echo(request: XrpcRequest) -> XrpcResponse:
        parts: t.List[bytes] = []
        while part := await t.cast('t.Awaitable[bytes]', request.read_chunk()):
            parts.append(part)
        return XrpcResponse(body=b''.join(parts))

    server = AsyncXrpcServer()
    server.http_routes['/route'] = echo
    app: t.Any = falcon.asgi.App(middleware=[Reader()])
    mount_xrpc(app, server)

    parts = [b'abc', b'def', b'ghi']
    messages = [{'type': 'http.request', 'body': part, 'more_body': part != b'ghi'} for part in parts]
    sent: t.List[t.Any] = []

    async def receive() -> t.Any:
        if messages:
            return messages.pop(0)

        return await asyncio.Event().wait()

    async def send(message: t.Any) -> None:
        sent.append(message)

    scope = {
        'type': 'http',
        'asgi': {'version': '3.0'},
        'http_version': '1.1',
        'method': 'POST',
        'path': '/route',
        'query_string': b'',
        'headers': [(b'transfer-encoding', b'chunked')],
    }
    asyncio.run(asyncio.wait_for(app(scope, receive, send), 5))

    status = sent[0]['status']
    assert status == 200 if size == 0 else status in (200, 500)
    assert status == 500 or b''.join(message.get('body', b'') for message in sent[1:]) == b'abcdefghi'
