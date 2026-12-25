import typing as t

import httpx
import pytest
from atproto_server import Context, XrpcResponse, XrpcServer

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance.app import DID, TokenAuth
from tests.test_atproto_server.conformance.harness import serve_wsgi
from tests.test_atproto_server.ext.helpers import (
    CREDENTIALS,
    add_subscription,
    assert_served,
    create_client,
    create_server,
)

bottle = pytest.importorskip('bottle')
pytest.importorskip('werkzeug')

from atproto_server.ext.bottle import get_request, mount_xrpc, require_auth  # noqa: E402


def test_mounted_application() -> None:
    events: t.List[str] = []
    inner = bottle.Bottle()
    mount_xrpc(inner, create_server(events))
    app = bottle.Bottle()
    app.mount('/api/', inner)

    client = create_client(app)
    assert_served(client, '/api')
    assert client.get('/xrpc/com.example.ping').status_code == 404
    assert events == ['started']


def test_lifespans_start_once_with_the_first_request_to_any_route() -> None:
    events: t.List[str] = []
    app = bottle.Bottle()
    app.get('/started', callback=lambda: {'events': events})
    mount_xrpc(app, create_server(events))
    assert events == []

    client = create_client(app)
    assert client.get('/started').json() == {'events': ['started']}
    assert_served(client)
    assert events == ['started']


def test_subscriptions_are_not_ignored() -> None:
    server = create_server()
    add_subscription(server)

    with pytest.raises(RuntimeError, match='WebSocket'):
        mount_xrpc(bottle.Bottle(), server)

    app = bottle.Bottle()
    mount_xrpc(app, server, subscriptions='skip')
    assert_served(create_client(app))


def test_request_of_the_framework() -> None:
    server = XrpcServer()

    @server.query(lexicons.PING)
    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message=t.cast('t.Any', get_request(ctx).query)['name'])

    app = bottle.Bottle()
    mount_xrpc(app, server)

    assert create_client(app).get('/xrpc/com.example.ping?name=a').json() == {'message': 'a'}


def test_guarded_callback_with_arguments_and_a_path_outside_of_latin() -> None:
    app = bottle.Bottle()

    @require_auth(TokenAuth())
    def save(user: str, name: str) -> t.Dict[str, t.Any]:
        return {'user': user, 'name': name, 'text': bottle.request.json}

    app.route('/notes/<name>', 'POST', save)
    with serve_wsgi(app) as url, httpx.Client(base_url=url) as client:
        assert client.post('/notes/\N{BUTTERFLY}', json='a').status_code == 401
        assert client.post('/notes/\N{BUTTERFLY}', json='a', headers=CREDENTIALS).json() == {
            'user': DID,
            'name': '\N{BUTTERFLY}',
            'text': 'a',
        }


def test_line_break_is_a_part_of_a_path() -> None:
    app = bottle.Bottle()
    mount_xrpc(app, create_server())

    client = create_client(app)
    assert client.get('/xrpc/com.example.ping%0A').status_code == 400
    assert client.get('/.well-known/did.json%0A').status_code == 404


def test_empty_body_is_closed() -> None:
    events: t.List[str] = []

    class Source(t.Iterator[bytes]):
        def __next__(self) -> bytes:
            raise StopIteration

        def close(self) -> None:
            events.append('closed')

    server = XrpcServer()
    server.http_routes['/empty'] = lambda _: XrpcResponse(body=Source())
    app = bottle.Bottle()
    mount_xrpc(app, server)

    assert create_client(app).get('/empty').content == b''
    assert events == ['closed']


def test_second_server_is_refused() -> None:
    app = bottle.Bottle()
    mount_xrpc(app, XrpcServer())

    with pytest.raises(RuntimeError, match='already'):
        mount_xrpc(app, XrpcServer())
