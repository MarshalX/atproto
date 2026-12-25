import json
import typing as t

import httpx
import pytest

from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.app import Probe, build_server
from tests.test_atproto_server.conformance.conftest import RunningApp
from tests.test_atproto_server.conformance.harness import Feature, Harness, needs
from tests.test_atproto_server.websocket_client import connect


@pytest.fixture(scope='module')
def mount() -> str:
    return '/nested/api'


@needs(Feature.MOUNT)
def test_methods_are_served_under_the_prefix(app: RunningApp) -> None:
    assert app.http.get('/xrpc/com.example.ping').json() == {'message': 'pong'}
    assert app.http.get('/xrpc/com.example.ping/').json() == {'message': 'pong'}
    assert app.http.get('/xrpc/_health').json() == {'status': 'ok'}
    assert app.http.get('/xrpc/com.example.unknown').status_code == 501


@needs(Feature.MOUNT)
def test_http_routes_are_served_under_the_prefix(app: RunningApp) -> None:
    assert app.http.get('/.well-known/did.json').json() == application.DID_DOCUMENT


@needs(Feature.MOUNT)
def test_url_of_the_request_has_the_prefix(app: RunningApp) -> None:
    app.http.get('/xrpc/com.example.ping?a=1')
    (request,) = app.probe.requests

    assert request.nsid == 'com.example.ping'
    assert request.url == f'{app.url}/nested/api/xrpc/com.example.ping?a=1'


def _add_root_path(app: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    async def outer(scope: t.Dict[str, t.Any], receive: t.Any, send: t.Any) -> None:
        await app(scope if scope['type'] == 'lifespan' else {**scope, 'root_path': '/api'}, receive, send)

    return outer


def test_proxy_that_strips_the_prefix(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    for module in harness.requires:
        pytest.importorskip(module)
    if 'uvicorn' not in harness.requires:
        pytest.skip('Only ASGI has a root path apart from the path')

    import uvicorn

    class Config(uvicorn.Config):
        def __init__(self, app: t.Any, **kwargs: t.Any) -> None:
            super().__init__(_add_root_path(app), **kwargs)

    monkeypatch.setattr(uvicorn, 'Config', Config)

    server = build_server(Probe(''), is_async=True)
    headers = {'authorization': f'Bearer {application.TOKEN}'}
    with harness.serve(server, '') as url:
        ping = httpx.get(f'{url}/xrpc/com.example.ping')
        document = httpx.get(f'{url}/.well-known/did.json')
        socket_url = f'{url}/xrpc/com.example.subscribeJson'.replace('http', 'ws', 1)
        with connect(socket_url, additional_headers=headers, close_timeout=1) as connection:
            message = connection.recv(timeout=10)

    assert ping.json() == {'message': 'pong'}
    assert document.json() == application.DID_DOCUMENT
    assert json.loads(message)['payload']['seq'] == 1
