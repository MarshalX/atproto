"""What a client with an OAuth session connects to. Requests go over real sockets; only name resolution is replaced."""

import asyncio
import contextlib
import dataclasses
import socket
import ssl
import subprocess
import sys
import typing as t
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import httpx
import pytest
import typing_extensions as te
from atproto_client import AsyncClient, Client, _guarded_http
from atproto_client.exceptions import InvokeTimeoutError, NetworkError, ResponseTooLargeError
from atproto_client.request import AsyncRequest, Request, Response
from atproto_core._guarded_transport import AsyncGuardedTransport, GuardedTransport
from atproto_oauth import AsyncOAuthClient, AsyncOAuthSession, MemoryStore, OAuthClient, OAuthSession

from tests.test_atproto_core.test_guarded_transport import _allow_loopback, _create_certificate
from tests.test_atproto_oauth.fake_server import DID, HANDLE, FakeServer, fake_id_resolver, get_stored_session

_LOOPBACK = '127.0.0.1'
_PRIVATE = '10.0.0.1'
_NSID = 'com.example.get'


class _Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    @te.override
    def log_message(self, format: str, *args: t.Any) -> None: ...

    @property
    def _server(self) -> '_Server':
        return t.cast('_Server', self.server)

    @te.override
    def setup(self) -> None:
        super().setup()
        self._server.connections += 1

    def do_GET(self) -> None:
        self._server.requests.append((self.path, dict(self.headers.items())))
        location = self._server.locations.get(self.path)
        if location is not None:
            self.send_response(307)
            self.send_header('Location', location)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return

        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(self._server.body) + self._server.missing))
        self.end_headers()
        self.wfile.write(self._server.body)


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, context: t.Optional[ssl.SSLContext] = None) -> None:
        super().__init__((_LOOPBACK, 0), _Handler)
        if context is not None:
            self.socket = context.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)

        self.requests: t.List[t.Tuple[str, t.Dict[str, str]]] = []
        self.locations: t.Dict[str, str] = {}
        self.connections = 0
        self.body = b'body'
        self.missing = 0
        self.url = f'http://{_LOOPBACK}:{self.server_port}'
        Thread(target=self.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True).start()

    @te.override
    def server_bind(self) -> None:
        # the base class also looks up the name of the host, which takes seconds on some systems
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_port = self.server_address[1]

    @te.override
    def handle_error(self, request: t.Any, client_address: t.Any) -> None: ...

    def close(self) -> None:
        self.shutdown()
        self.server_close()


@pytest.fixture(autouse=True)
def _real_network(monkeypatch: pytest.MonkeyPatch) -> None:
    addresses = {'pds.example': _LOOPBACK, 'other.example': _LOOPBACK, 'private.example': _PRIVATE}
    real_getaddrinfo = socket.getaddrinfo

    def getaddrinfo(host: t.Any, port: t.Any, *args: t.Any, **kwargs: t.Any) -> t.List[t.Any]:
        name = host.decode() if isinstance(host, bytes) else host
        return real_getaddrinfo(addresses.get(name, _LOOPBACK), port, type=socket.SOCK_STREAM)

    monkeypatch.setattr(socket, 'getaddrinfo', getaddrinfo)
    monkeypatch.setattr('urllib.request.getproxies', dict)
    monkeypatch.setattr(_guarded_http, 'GuardedTransport', GuardedTransport)
    monkeypatch.setattr(_guarded_http, 'AsyncGuardedTransport', AsyncGuardedTransport)


@pytest.fixture
def server() -> t.Iterator[_Server]:
    server = _Server()
    yield server
    server.close()


@pytest.fixture
def other_server() -> t.Iterator[_Server]:
    server = _Server()
    yield server
    server.close()


class _TlsPds(t.NamedTuple):
    server: _Server
    url: str
    context: ssl.SSLContext


@pytest.fixture
def tls_pds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> t.Iterator[_TlsPds]:
    """PDS that passes the checks: HTTPS and an address that counts as public here."""
    monkeypatch.setattr(_guarded_http, 'is_public_address', _allow_loopback)
    certificate = _create_certificate(tmp_path, 'pds.example')
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.minimum_version = ssl.TLSVersion.TLSv1_2
    server_context.load_cert_chain(certificate)

    server = _Server(server_context)
    yield _TlsPds(
        server, f'https://pds.example:{server.server_port}', ssl.create_default_context(cafile=str(certificate))
    )
    server.close()


def _create_stored_client(client_type: t.Any, pds: str, **options: t.Any) -> t.Any:
    """Create an OAuth client with a stored session of an account on the given PDS."""
    fake = FakeServer()
    store = MemoryStore()
    oauth = OAuthClient.loopback(transport=fake.transport, id_resolver=fake_id_resolver(fake), session_store=store)
    oauth.callback(fake.approve(oauth.authorize(HANDLE)))
    data = get_stored_session(store)
    store.set(DID, dataclasses.replace(data, token_set=dataclasses.replace(data.token_set, aud=pds)))
    return client_type.loopback(session_store=store, **options)


class _Caller(te.Protocol):
    def __call__(self, pds: str, *urls: str, **options: t.Any) -> t.List[t.Any]: ...


@pytest.fixture(params=['sync', 'async'])
def call(request: pytest.FixtureRequest) -> _Caller:
    """Restore a session, log a client in and request the URLs one after another, or call a method of the PDS."""

    def run(
        pds: str,
        *urls: str,
        change: t.Callable[[t.Any], t.Any] = lambda client: client,
        max_response_size: t.Any = 'auto',
        request_options: t.Optional[t.Dict[str, t.Any]] = None,
        **options: t.Any,
    ) -> t.List[t.Any]:
        client = Client(request=Request(**(request_options or {})))
        session = _create_stored_client(OAuthClient, pds, **options).restore(DID)
        client.login_oauth(session, max_response_size=max_response_size)
        client = change(client)
        try:
            return [client.request.get(url) for url in urls] or [client.invoke_query(_NSID)]
        finally:
            client.request.close()

    async def run_async(
        pds: str,
        *urls: str,
        change: t.Callable[[t.Any], t.Any] = lambda client: client,
        max_response_size: t.Any = 'auto',
        request_options: t.Optional[t.Dict[str, t.Any]] = None,
        **options: t.Any,
    ) -> t.List[t.Any]:
        client = AsyncClient(request=AsyncRequest(**(request_options or {})))
        session = await _create_stored_client(AsyncOAuthClient, pds, **options).restore(DID)
        await client.login_oauth(session, max_response_size=max_response_size)
        client = change(client)
        try:
            return [await client.request.get(url) for url in urls] or [await client.invoke_query(_NSID)]
        finally:
            await client.request.close()

    def run_in_loop(pds: str, *urls: str, **options: t.Any) -> t.List[t.Any]:
        return asyncio.run(run_async(pds, *urls, **options))

    return run if request.param == 'sync' else run_in_loop


_CHANGES: t.Final[t.Dict[str, t.Callable[[t.Any], t.Any]]] = {
    'client': lambda client: client,
    'clone': lambda client: client.clone(),
    'proxied': lambda client: client.with_proxy('bsky_chat', 'did:web:api.bsky.chat'),
    'chat': lambda client: client.with_bsky_chat_proxy(),
    'labelers': lambda client: client.with_bsky_labeler().clone(),
}


@pytest.mark.parametrize('change', _CHANGES.values(), ids=_CHANGES)
def test_pds_name_of_a_private_address_is_refused(
    call: _Caller, server: _Server, change: t.Callable[[t.Any], t.Any]
) -> None:
    with pytest.raises(NetworkError) as error:
        call(f'https://pds.example:{server.server_port}', change=change)

    assert 'no address' in str(error.value.__cause__)
    assert server.connections == 0


def test_other_host_is_checked(call: _Caller, server: _Server) -> None:
    for url in (server.url, f'https://video.example:{server.server_port}/', f'http://pds.example:{server.server_port}'):
        with pytest.raises(NetworkError) as error:
            call('https://pds.example', url)
        assert str(error.value) == str(error.value.__cause__) != ''

    assert server.connections == 0


@pytest.mark.parametrize('scheme', ['http', 'https'])
@pytest.mark.parametrize('host', [_LOOPBACK, 'localhost', 'pds.internal', 'private.example', '[::ffff:127.0.0.1]'])
def test_redirect_to_a_private_address_is_refused(
    call: _Caller, server: _Server, tls_pds: _TlsPds, scheme: str, host: str
) -> None:
    tls_pds.server.locations[f'/xrpc/{_NSID}'] = f'{scheme}://{host}:{server.server_port}/admin'

    with pytest.raises(NetworkError) as error:
        call(tls_pds.url, request_options={'verify': tls_pds.context})

    assert isinstance(error.value.__cause__, httpx.TransportError)
    assert len(tls_pds.server.requests) == 1
    assert server.connections == 0


def test_redirect_to_a_public_host_is_followed(call: _Caller, tls_pds: _TlsPds) -> None:
    tls_pds.server.locations[f'/xrpc/{_NSID}'] = f'{tls_pds.url}/file'

    (response,) = call(tls_pds.url, request_options={'verify': tls_pds.context})
    assert response.content == b'body'
    assert [path for path, _ in tls_pds.server.requests] == [f'/xrpc/{_NSID}', '/file']


def test_allow_private_network_is_taken_from_the_oauth_client(call: _Caller, server: _Server) -> None:
    with pytest.raises(NetworkError):
        # the server does not speak TLS, but the connection is made
        call(f'https://pds.internal:{server.server_port}', allow_private_network=True)

    assert server.connections == 1

    with pytest.raises(NetworkError):
        call('https://pds.internal', server.url, allow_private_network=True)

    assert server.connections == 1


@pytest.mark.parametrize('target', ['other_port', 'other_host'])
def test_tokens_do_not_follow_a_redirect_to_another_origin(
    call: _Caller, server: _Server, other_server: _Server, target: str
) -> None:
    host = _LOOPBACK if target == 'other_port' else 'other.example'
    server.locations[f'/xrpc/{_NSID}'] = f'http://{host}:{other_server.server_port}/file'

    (response,) = call(server.url, allow_http=True)
    assert response.content == b'body'

    ((_, sent),) = server.requests
    assert sent['Authorization'].startswith('DPoP ')
    assert sent['DPoP']

    ((_, forwarded),) = other_server.requests
    assert not {'authorization', 'dpop'} & {name.lower() for name in forwarded}


def test_tokens_do_not_follow_a_redirect_with_a_custom_transport(call: _Caller) -> None:
    requests: t.List[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.host == 'pds.example':
            return httpx.Response(307, headers={'Location': 'https://other.example/a'})

        return httpx.Response(200)

    transport = httpx.MockTransport(handle)
    call('https://pds.example', request_options={'transport': transport})
    assert ['DPoP' in request.headers for request in requests] == [True, False]
    assert ['Authorization' in request.headers for request in requests] == [True, False]


def test_upgrade_to_https_is_another_origin(call: _Caller) -> None:
    requests: t.List[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.scheme == 'http':
            return httpx.Response(307, headers={'Location': 'https://pds.example/a'})

        return httpx.Response(200)

    call('http://pds.example', request_options={'transport': httpx.MockTransport(handle)}, allow_http=True)
    assert ['Authorization' in request.headers for request in requests] == [True, False]


def test_answer_of_another_origin_does_not_end_the_session() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == 'pds.example':
            return httpx.Response(307, headers={'Location': 'https://other.example/a'})

        return httpx.Response(401, headers={'WWW-Authenticate': 'DPoP error="invalid_token"', 'DPoP-Nonce': 'foreign'})

    oauth = _create_stored_client(OAuthClient, 'https://pds.example')
    session = oauth.restore(DID)
    with httpx.Client(transport=httpx.MockTransport(handle), auth=session.httpx_auth, follow_redirects=True) as client:
        assert client.get('https://pds.example/').status_code == 401

    assert oauth._nonces.get('https://pds.example') is None
    assert oauth.restore(DID, refresh=False).did == DID


def test_custom_transport_is_not_checked(call: _Caller) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=str(request.url)))

    responses = call(
        'https://pds.example', 'http://127.0.0.1/', 'https://a.internal/', request_options={'transport': transport}
    )
    assert [response.content for response in responses] == [b'http://127.0.0.1/', b'https://a.internal/']


def test_connections_are_reused(call: _Caller, server: _Server) -> None:
    urls = [f'{server.url}/{index}' for index in range(5)]

    assert len(call(server.url, *urls, allow_http=True)) == 5
    assert server.connections == 1


def test_response_limit_and_timeout_apply(call: _Caller, server: _Server) -> None:
    server.body = b'a' * 100_000
    with pytest.raises(ResponseTooLargeError):
        call(server.url, server.url, allow_http=True, max_response_size=1000)

    (response,) = call(server.url, server.url, allow_http=True)
    assert response.content == server.body

    server.missing = 1
    with pytest.raises(InvokeTimeoutError):
        call(server.url, server.url, allow_http=True, request_options={'timeout': 0.2})


def test_client_without_an_oauth_session_is_not_checked(server: _Server) -> None:
    client = Client(server.url)
    session = _create_stored_client(OAuthClient, 'https://pds.example').restore(DID)

    client.login_oauth(session)
    with pytest.raises(NetworkError):
        client.request.get(server.url)

    client.logout_oauth()
    assert client.request.get(server.url).content == b'body'


def test_policy_follows_the_session(server: _Server) -> None:
    client = Client()
    clone = client.clone()
    strict, relaxed = (
        _create_stored_client(OAuthClient, server.url, allow_http=allow_http).restore(DID)
        for allow_http in (False, True)
    )

    for session, is_allowed in ((strict, False), (relaxed, True), (strict, False)):
        client.login_oauth(session)
        for user in (client, clone):
            with contextlib.nullcontext() if is_allowed else pytest.raises(NetworkError):
                user.request.get(server.url)


def test_replaced_http_client_is_used() -> None:
    client = Client()
    client.request._client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b'mine')))
    client.login_oauth(_create_stored_client(OAuthClient, 'https://pds.example').restore(DID))

    response = client.request.get('http://127.0.0.1/')
    assert isinstance(response, Response)
    assert response.content == b'mine'


def test_client_loads_the_checks_only_when_they_are_needed() -> None:
    code = (
        'import sys; from atproto_client import AsyncClient, Client; Client(); AsyncClient();'
        'assert "atproto_client._guarded_http" not in sys.modules'
    )
    subprocess.run([sys.executable, '-c', code], check=True)  # noqa: S603


@pytest.mark.parametrize('session_type', [OAuthSession, AsyncOAuthSession])
def test_session_tells_what_its_client_allows(session_type: t.Any) -> None:
    data = _create_stored_client(OAuthClient, 'https://pds.example').restore(DID)._data
    for allow_http in (False, True):
        for allow_private_network in (False, True):
            client = OAuthClient.loopback(allow_http=allow_http, allow_private_network=allow_private_network)
            session = session_type(client, data)
            assert (session.allow_http, session.allow_private_network) == (allow_http, allow_private_network)


def test_clone_of_the_request_is_checked(call: _Caller, server: _Server) -> None:
    def replace_request(client: t.Any) -> t.Any:
        client._request = client.request.clone()
        return client

    with pytest.raises(NetworkError):
        call('https://pds.example', server.url, change=replace_request)

    assert server.connections == 0


@pytest.mark.asyncio
async def test_close_closes_every_connection_pool(server: _Server) -> None:
    client, async_client = Client(), AsyncClient()
    client.login_oauth(_create_stored_client(OAuthClient, server.url, allow_http=True).restore(DID))
    await async_client.login_oauth(
        await _create_stored_client(AsyncOAuthClient, server.url, allow_http=True).restore(DID)
    )
    client.request.get(server.url)
    await async_client.request.get(server.url)

    client.request.close()
    await async_client.request.close()

    for request in (client.request, async_client.request):
        assert [guarded.is_closed for guarded in request._guarded_clients.values()] == [True]

    with pytest.raises(RuntimeError, match='closed'):
        client.request.get(server.url)
