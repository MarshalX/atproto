"""Middleware behind every framework, some of which answer such requests themselves."""

import typing as t

import httpx
import pytest
from atproto_server import AsyncXrpcServer, XrpcResponse, XrpcServer
from atproto_server.middleware import CORS, Cache, RateLimit, RequestId, Window

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance.harness import Harness
from tests.test_atproto_server.helpers import returning

APP: t.Final = 'https://app.example.com'
PING: t.Final = '/xrpc/com.example.ping'
WELL_KNOWN: t.Final = '/.well-known/did.json'
PREFLIGHT: t.Final = {
    'origin': APP,
    'access-control-request-method': 'POST',
    'access-control-request-headers': 'authorization',
}


@pytest.fixture(scope='module')
def client(harness: Harness) -> t.Iterator[httpx.Client]:
    for module in harness.requires:
        pytest.importorskip(module)

    server = (AsyncXrpcServer if harness.is_async else XrpcServer)(trusted_proxies=['127.0.0.1'])
    server.middleware(RequestId())
    server.middleware(CORS([APP], credentials=True))
    server.add(
        lexicons.PING,
        returning(lexicons.PingResponse(message='pong')),
        middleware=[RateLimit(Window(2, 60), key='address'), Cache(60)],
    )
    server.http_routes[WELL_KNOWN] = returning(XrpcResponse.from_json({}))
    with harness.serve(server, '') as url, httpx.Client(base_url=url, timeout=None) as client:
        yield client


@pytest.mark.parametrize('path', [PING, '/xrpc/com.example.unknown', WELL_KNOWN])
def test_preflight(client: httpx.Client, path: str) -> None:
    response = client.options(path, headers=PREFLIGHT)

    assert response.status_code == 204, response.text
    assert response.content == b''
    assert response.headers.get_list('access-control-allow-origin') == [APP]
    assert response.headers['access-control-allow-headers'] == 'authorization'
    assert response.headers['access-control-allow-credentials'] == 'true'
    assert response.headers['x-request-id']


def test_error_is_readable_by_pages(client: httpx.Client) -> None:
    response = client.get('/xrpc/com.example.unknown', headers={'origin': APP})

    assert response.status_code == 501
    assert response.headers['access-control-allow-origin'] == APP


def test_known_answer_has_no_body(client: httpx.Client) -> None:
    headers = {'x-forwarded-for': '198.51.100.1'}
    etag = client.get(PING, headers=headers).headers['etag']
    response = client.get(PING, headers={**headers, 'if-none-match': etag})

    assert response.status_code == 304
    assert response.content == b''
    assert response.headers['etag'] == etag
    assert client.get(WELL_KNOWN).status_code == 200


def test_clients_behind_a_proxy_are_limited_apart(client: httpx.Client) -> None:
    def get(address: str) -> httpx.Response:
        return client.get(PING, headers={'x-forwarded-for': f'1.2.3.4, {address}'})

    assert [get('198.51.100.2').status_code for _ in range(3)] == [200, 200, 429]
    assert get('198.51.100.3').status_code == 200
    assert get('198.51.100.2').headers['retry-after']
