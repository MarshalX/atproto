import typing as t

import pytest
from atproto_server import XrpcResponse, XrpcRouter, XrpcServer
from atproto_server.exceptions import ForbiddenError
from atproto_server.middleware import CORS

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, failing, returning
from tests.test_atproto_server.middleware.helpers import create_request, create_server, send, serve

APP: t.Final = 'https://app.example.com'
PING: t.Final = 'com.example.ping'


def _create(is_async: bool, cors: CORS) -> AnyServer:
    server = create_server(is_async)
    server.middleware(cors)
    server.add(lexicons.PING, returning({'message': 'pong'}))
    server.add(lexicons.WAIT, failing(ForbiddenError()))
    server.http_routes['/.well-known/did.json'] = returning(XrpcResponse.from_json({}))
    return server


def _preflight(origin: str = APP, **headers: str) -> t.Dict[str, t.Any]:
    names = {name.replace('_', '-'): value for name, value in headers.items()}
    return {
        'method': 'OPTIONS',
        'headers': {'origin': origin, 'access-control-request-method': 'POST', **names},
    }


@pytest.mark.parametrize('nsid', [PING, 'com.example.unknown', 'not an nsid', '_health'])
def test_preflight_is_answered_before_routing(is_async: bool, nsid: str) -> None:
    server = _create(is_async, CORS())
    response = send(server, nsid, **_preflight(access_control_request_headers='authorization, dpop'))

    assert response.status == 204
    assert response.body == b''
    assert dict(response.headers) == {
        'access-control-allow-origin': '*',
        'access-control-allow-methods': 'GET, HEAD, POST',
        'access-control-allow-headers': 'authorization, dpop',
        'access-control-max-age': '86400',
        'vary': 'Access-Control-Request-Headers',
    }


def test_preflight_of_an_extra_route(is_async: bool) -> None:
    server = _create(is_async, CORS())
    path = '/.well-known/did.json'

    assert serve(server, create_request(server, '', **_preflight()), path).status == 204
    assert serve(server, create_request(server, ''), path).headers['access-control-allow-origin'] == '*'


@pytest.mark.parametrize('nsid', [PING, 'com.example.wait', 'com.example.unknown', '_health'])
def test_every_answer_is_readable(is_async: bool, nsid: str) -> None:
    response = send(_create(is_async, CORS(expose=['X-Total'])), nsid)

    assert response.headers['access-control-allow-origin'] == '*'
    exposed = response.headers['access-control-expose-headers'].split(', ')
    assert {'RateLimit-Remaining', 'DPoP-Nonce', 'atproto-repo-rev', 'atproto-content-labelers', 'X-Total'} <= {
        *exposed
    }


@pytest.mark.parametrize('origin', ['https://evil.example', 'null', APP + '.evil.example', APP.upper(), APP + ':8443'])
def test_other_origins_get_nothing(is_async: bool, origin: str) -> None:
    server = _create(is_async, CORS([APP], credentials=True))

    for response in (send(server, PING, **_preflight(origin)), send(server, PING, headers={'origin': origin})):
        assert not [name for name in response.headers if name.startswith('access-control')]
        assert 'Origin' in response.headers['vary']


def test_listed_origin_with_credentials(is_async: bool) -> None:
    server = _create(is_async, CORS([APP], credentials=True))

    for response in (send(server, PING, **_preflight()), send(server, PING, headers={'origin': APP})):
        assert response.headers['access-control-allow-origin'] == APP
        assert response.headers['access-control-allow-credentials'] == 'true'
        assert 'Origin' in response.headers['vary']


def test_requested_headers_cannot_inject(is_async: bool) -> None:
    response = send(_create(is_async, CORS()), PING, **_preflight(access_control_request_headers='a\r\nset-cookie: b'))

    assert response.status == 204
    assert 'access-control-allow-headers' not in response.headers


def test_ordinary_options_request_is_not_a_preflight(is_async: bool) -> None:
    assert send(_create(is_async, CORS()), PING, method='OPTIONS').status == 405


@pytest.mark.parametrize(
    'origin', ['null', '', 'app.example.com', f'{APP}/', f'{APP}/path', 'https://*.example.com/', 'HTTPS://a.example']
)
def test_malformed_origin_is_refused(origin: str) -> None:
    with pytest.raises(ValueError, match='Origin must look like'):
        CORS([origin])


def test_wildcard_never_has_credentials() -> None:
    with pytest.raises(ValueError, match='Credentials need a list of origins'):
        CORS(credentials=True)
    with pytest.raises(ValueError, match='Origin must look like'):
        CORS(['*'], credentials=True)
    with pytest.raises(TypeError, match='collection'):
        CORS(t.cast('t.Any', APP))


def test_only_a_server_takes_it() -> None:
    with pytest.raises(TypeError, match='only around a whole server'):
        t.cast('t.Any', XrpcRouter()).middleware(CORS())
    with pytest.raises(TypeError, match='only around a whole server'):
        t.cast('t.Any', XrpcServer()).query(lexicons.PING, middleware=[CORS()])


@pytest.mark.parametrize('path', ['/xrpc/com.example.ping', '/.well-known/did.json'])
def test_flask_answers_options_without_the_middleware(path: str) -> None:
    flask = pytest.importorskip('flask')
    from atproto_server.ext.flask import mount_xrpc

    server = XrpcServer()
    server.add(lexicons.PING, returning({'message': 'pong'}))
    server.http_routes['/.well-known/did.json'] = returning(XrpcResponse.from_json({}))
    app = flask.Flask('tests')
    mount_xrpc(app, server)

    response = app.test_client().options(path)
    assert response.status_code == 200
    assert 'GET' in response.headers['allow']
