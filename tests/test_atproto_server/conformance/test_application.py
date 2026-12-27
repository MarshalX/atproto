"""The server next to the rest of an application."""

import typing as t

import httpx
import pytest
import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest, XrpcResponse, XrpcServer
from atproto_server.auth import AsyncAuth, Auth

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.harness import ROUTE_LXM, AnyServer, Feature, Harness, needs
from tests.test_atproto_server.helpers import returning


@pytest.fixture
def events() -> t.List[str]:
    return []


@pytest.fixture
def server(harness: Harness, events: t.List[str]) -> AnyServer:
    for module in harness.requires:
        pytest.importorskip(module)

    server = AsyncXrpcServer() if harness.is_async else XrpcServer()
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='pong')))
    server.add(lexicons.UPLOAD, returning_size_async if harness.is_async else returning_size)
    server.http_routes['/size'] = answer_size_async if harness.is_async else answer_size
    _add_lifespan(server, events)
    return server


def returning_size(data: bytes, ctx: Context[None]) -> lexicons.UploadResponse:
    return lexicons.UploadResponse(size=len(data), sha256='')


async def returning_size_async(data: bytes, ctx: Context[None]) -> lexicons.UploadResponse:
    return returning_size(data, ctx)


def answer_size(request: XrpcRequest) -> XrpcResponse:
    size = sum(map(len, iter(t.cast('t.Callable[[], bytes]', request.read_chunk), b'')))
    return XrpcResponse.from_json({'size': size})


async def answer_size_async(request: XrpcRequest) -> XrpcResponse:
    size = 0
    while chunk := await t.cast('t.Awaitable[bytes]', request.read_chunk()):
        size += len(chunk)

    return XrpcResponse.from_json({'size': size})


class NsidAuth(Auth[str]):
    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return nsid


class AsyncNsidAuth(AsyncAuth[str]):
    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return nsid


def _create_auth(harness: Harness) -> t.Any:
    return application.AsyncTokenAuth() if harness.is_async else application.TokenAuth()


def _add_lifespan(server: AnyServer, events: t.List[str]) -> None:
    def lifespan() -> t.Iterator[None]:
        events.append('server started')
        yield
        events.append('server stopped')

    async def lifespan_async() -> t.AsyncIterator[None]:
        events.append('server started')
        yield
        events.append('server stopped')

    if isinstance(server, AsyncXrpcServer):
        server.lifespan(lifespan_async)
    else:
        server.lifespan(lifespan)


def _report_shutdown(server: AnyServer, events: t.List[str]) -> t.Callable[[], t.Any]:
    shutdown = server.shutdown

    def report() -> None:
        shutdown()
        events.append('shutdown is over')

    async def report_async() -> None:
        await t.cast('t.Awaitable[None]', shutdown())
        events.append('shutdown is over')

    return report_async if server.is_async else report


@pytest.fixture
def client(harness: Harness, server: AnyServer, events: t.List[str]) -> t.Iterator[httpx.Client]:
    def is_allowed(_: object) -> bool:
        return 'forbidden' not in events

    guarded = _create_auth(harness).require(is_allowed)
    with harness.serve_with_route(server, guarded, events) as url, httpx.Client(base_url=url, timeout=None) as client:
        yield client


@needs(Feature.SHUTDOWN)
def test_lifespans_of_the_server_run(
    harness: Harness, server: AnyServer, events: t.List[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # the end of an event loop finishes lifespans as well, which is not a shutdown
    monkeypatch.setattr(server, 'shutdown', _report_shutdown(server, events))
    with harness.serve(server, ''):
        assert events == ['server started']

    assert events == ['server started', 'server stopped', 'shutdown is over']


@needs(Feature.ROUTE_AUTH, Feature.SHUTDOWN)
def test_lifespans_of_the_application_run_as_well(harness: Harness, server: AnyServer, events: t.List[str]) -> None:
    with harness.serve_with_route(server, _create_auth(harness), events):
        assert sorted(events) == ['app started', 'server started']

    assert sorted(events[2:]) == ['app stopped', 'server stopped']


@needs(Feature.ROUTE_AUTH)
def test_methods_and_ordinary_routes_live_together(client: httpx.Client) -> None:
    assert client.get('/open').text == 'open'
    assert client.get('/xrpc/com.example.ping').json() == {'message': 'pong'}
    assert client.get('/elsewhere').status_code == 404


@needs(Feature.ROUTE_AUTH)
def test_good_credentials_reach_an_ordinary_route(client: httpx.Client) -> None:
    response = client.get('/me', headers={'authorization': f'Bearer {application.TOKEN}'})

    assert (response.status_code, response.text) == (200, application.DID)


@needs(Feature.ROUTE_AUTH)
def test_ordinary_route_asks_for_a_token_of_its_method(harness: Harness, server: AnyServer) -> None:
    auth = AsyncNsidAuth() if harness.is_async else NsidAuth()
    with harness.serve_with_route(server, auth, []) as url:
        assert httpx.get(f'{url}/me').text == ROUTE_LXM


@needs(Feature.ROUTE_AUTH, Feature.EARLY_READ)
@pytest.mark.parametrize('path', ['/xrpc/com.example.upload', '/size'])
@pytest.mark.parametrize('is_chunked', [False, True])
def test_body_that_the_application_has_read(client: httpx.Client, path: str, is_chunked: bool) -> None:
    parts = [b'a' * 40_000] * 2
    response = client.post(path, content=iter(parts) if is_chunked else b''.join(parts))

    assert (response.status_code, response.json().get('size')) == (200, 80_000)
    assert client.post(path, content=b'').json()['size'] == 0


@needs(Feature.ROUTE_AUTH)
def test_ordinary_route_refuses_a_request_without_credentials(client: httpx.Client) -> None:
    response = client.get('/me')

    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'
    assert response.headers['content-type'].startswith('application/json')
    assert response.json() == {'error': 'AuthenticationRequired', 'message': 'Authentication required'}


@needs(Feature.ROUTE_AUTH)
def test_ordinary_route_refuses_bad_credentials(client: httpx.Client) -> None:
    response = client.get('/me', headers={'authorization': f'Bearer {application.SECRET}'})

    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'
    assert response.json() == {'error': 'InvalidToken', 'message': 'Unknown token'}


@needs(Feature.ROUTE_AUTH)
def test_ordinary_route_refuses_a_caller_that_is_not_allowed(client: httpx.Client, events: t.List[str]) -> None:
    events.append('forbidden')
    response = client.get('/me', headers={'authorization': f'Bearer {application.TOKEN}'})

    assert response.status_code == 403
    assert response.json()['error'] == 'Forbidden'
