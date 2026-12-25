"""Parts of the tests of WSGI frameworks."""

import socket
import typing as t
from wsgiref.util import setup_testing_defaults

import httpx
from atproto_server import Context, XrpcResponse, XrpcServer

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance.app import TOKEN
from tests.test_atproto_server.helpers import returning

CREDENTIALS: t.Final = {'authorization': f'Bearer {TOKEN}'}
DID_DOCUMENT: t.Final = {'id': 'did:web:example.com'}


def create_server(events: t.Optional[t.List[str]] = None) -> XrpcServer:
    """Create a server with a query, a procedure, a route and a lifespan."""
    server = XrpcServer()
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='pong')))
    server.add(lexicons.TOUCH, returning(None))
    server.http_routes['/.well-known/did.json'] = lambda _: XrpcResponse.from_json(DID_DOCUMENT)

    @server.lifespan
    def lifespan() -> t.Iterator[None]:
        if events is not None:
            events.append('started')
        yield

    return server


def add_subscription(server: XrpcServer) -> None:
    def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[lexicons.Event]:
        yield lexicons.Event(seq=1)

    server.add(lexicons.SUBSCRIBE, subscribe)


def create_client(app: t.Any) -> httpx.Client:
    """Create a client that calls a WSGI application."""
    return httpx.Client(transport=httpx.WSGITransport(app), base_url='http://localhost')


def assert_served(client: httpx.Client, prefix: str = '') -> None:
    """Check that all kinds of paths of the server work."""
    assert client.get(f'{prefix}/xrpc/com.example.ping').json() == {'message': 'pong'}
    assert client.get(f'{prefix}/xrpc/_health').json() == {'status': 'ok'}
    assert client.get(f'{prefix}/.well-known/did.json').json() == DID_DOCUMENT
    assert client.post(f'{prefix}/xrpc/com.example.touch').status_code == 200


def post_raw(url: str, path: str, body: bytes, headers: t.Dict[str, str]) -> bytes:
    """Send a body as it is, close the sending side and get the status."""
    lines = [f'POST {path} HTTP/1.1', 'Host: localhost', *(f'{name}: {value}' for name, value in headers.items())]
    address = httpx.URL(url)
    with socket.create_connection((address.host, address.port or 80), timeout=5) as connection:
        connection.sendall('\r\n'.join([*lines, '', '']).encode() + body)
        connection.shutdown(socket.SHUT_WR)
        return connection.makefile('rb').readline().split()[1]


def get_wsgi_status(app: t.Any, environ: t.Dict[str, t.Any]) -> str:
    """Call a WSGI application without a server."""
    statuses: t.List[str] = []

    def start_response(status: str, headers: object, exc_info: object = None) -> None:
        statuses.append(status)

    setup_testing_defaults(environ)
    list(app(environ, start_response))
    return statuses[0][:3]
