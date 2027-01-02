"""Requests over real sockets to servers of this process. Only name resolution is replaced."""

import asyncio
import contextlib
import datetime
import ipaddress
import socket
import ssl
import threading
import time
import typing as t
import urllib.request
from pathlib import Path

import httpcore
import httpx
import pytest
import typing_extensions as te
from atproto_core import _safe_http
from atproto_core._guarded_transport import (
    AsyncGuardedTransport,
    ForbiddenAddressError,
    GuardedTransport,
    _AsyncBackend,
    _DeadlineStream,
    _TimeShare,
    use_deadline,
)
from atproto_core._safe_http import AsyncHttpClient, HttpClient, HttpRequestError, HttpResponse, UnsafeUrlError
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from tests.clock import Clock

_LOOPBACK = '127.0.0.1'
_OK = b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok'

_Answer = t.Callable[[socket.socket], None]


class _Server:
    def __init__(self, answer: _Answer, context: t.Optional[ssl.SSLContext] = None) -> None:
        self._answer = answer
        self._context = context
        self._listener = socket.create_server((_LOOPBACK, 0))
        self.port: int = self._listener.getsockname()[1]
        self.connections = 0
        self.requests: t.List[bytes] = []
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self) -> None:
        self._listener.close()

    def _accept(self) -> None:
        while True:
            try:
                connection, _ = self._listener.accept()
            except OSError:
                return

            self.connections += 1
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        with contextlib.suppress(OSError):
            if self._context is not None:
                connection = self._context.wrap_socket(connection, server_side=True)

            with connection:
                while True:
                    request = connection.recv(65536)
                    if not request:
                        return
                    self.requests.append(request)
                    self._answer(connection)


_StartServer = t.Callable[..., _Server]


def _send_ok(connection: socket.socket) -> None:
    connection.sendall(_OK)


def _refuse(connection: socket.socket) -> None:
    connection.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n')


@pytest.fixture
def start_server() -> t.Iterator[_StartServer]:
    servers: t.List[_Server] = []

    def start(answer: _Answer = _send_ok, **options: t.Any) -> _Server:
        servers.append(_Server(answer, **options))
        return servers[-1]

    yield start

    for server in servers:
        server.close()


class _Names:
    """Answers of the resolver, one list of addresses per lookup. The last list repeats."""

    def __init__(self) -> None:
        self.answers: t.List[t.List[str]] = [[_LOOPBACK]]
        self.lookups: t.List[str] = []


@pytest.fixture
def names(monkeypatch: pytest.MonkeyPatch) -> _Names:
    names = _Names()
    real_getaddrinfo = socket.getaddrinfo

    def getaddrinfo(host: t.Any, port: t.Any, *args: t.Any, **kwargs: t.Any) -> t.List[t.Any]:
        name = host.decode() if isinstance(host, bytes) else host
        if not name.endswith('.example'):
            return real_getaddrinfo(host, port, *args, **kwargs)

        names.lookups.append(name)
        addresses = names.answers.pop(0) if len(names.answers) > 1 else names.answers[0]
        return [info for address in addresses for info in real_getaddrinfo(address, port, type=socket.SOCK_STREAM)]

    monkeypatch.setattr(socket, 'getaddrinfo', getaddrinfo)
    for name in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY'):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    monkeypatch.setattr('urllib.request.getproxies', dict)

    monkeypatch.setattr(_safe_http, 'GuardedTransport', GuardedTransport)
    monkeypatch.setattr(_safe_http, 'AsyncGuardedTransport', AsyncGuardedTransport)

    return names


_Request = t.Callable[..., t.List[HttpResponse]]


@pytest.fixture(params=['sync', 'async'])
def request_urls(request: pytest.FixtureRequest) -> _Request:
    """Request URLs one after another with one client."""

    def run(*urls: str, is_allowed: t.Any = None, **options: t.Any) -> t.List[HttpResponse]:
        client = HttpClient(None if is_allowed is None else GuardedTransport(is_allowed), **options)
        try:
            return [client.request('GET', url) for url in urls]
        finally:
            client.close()

    async def run_async(*urls: str, is_allowed: t.Any = None, **options: t.Any) -> t.List[HttpResponse]:
        client = AsyncHttpClient(None if is_allowed is None else AsyncGuardedTransport(is_allowed), **options)
        try:
            return [await client.request('GET', url) for url in urls]
        finally:
            await client.close()

    if request.param == 'sync':
        return run

    def run_in_loop(*urls: str, **options: t.Any) -> t.List[HttpResponse]:
        return asyncio.run(run_async(*urls, **options))

    return run_in_loop


def _allow_all(_: str) -> bool:
    return True


def _allow_loopback(address: str) -> bool:
    return address == _LOOPBACK


@pytest.mark.parametrize(
    'address',
    [
        _LOOPBACK,
        '0.0.0.0',  # noqa: S104
        '10.0.0.1',
        '100.64.0.1',
        '169.254.169.254',
        '224.0.0.1',
        '::1',
        '::ffff:127.0.0.1',
        '64:ff9b::7f00:1',
        'fd00::1',
        'fe80::1',
    ],
)
def test_public_name_of_a_private_address_is_refused(
    start_server: _StartServer, names: _Names, request_urls: _Request, address: str
) -> None:
    server = start_server()
    names.answers = [[address]]

    with pytest.raises(UnsafeUrlError, match='no address'):
        request_urls(f'https://attacker.example:{server.port}/')

    assert names.lookups == ['attacker.example']
    assert server.connections == 0


@pytest.mark.parametrize('option', ['allow_http', 'allow_private_network'])
def test_private_address_on_request(
    start_server: _StartServer, names: _Names, request_urls: _Request, option: str
) -> None:
    server = start_server()

    with pytest.raises(HttpRequestError) as error:
        request_urls(f'https://pds.example:{server.port}/', **{option: True})

    assert not isinstance(error.value, UnsafeUrlError)
    assert server.connections == 1


def test_checked_address_is_the_one_that_is_used(
    start_server: _StartServer, names: _Names, request_urls: _Request
) -> None:
    server = start_server()
    names.answers = [[_LOOPBACK], ['::1']]

    (response,) = request_urls(f'http://a.example:{server.port}/', is_allowed=_allow_loopback, allow_http=True)

    assert response.content == b'ok'
    assert names.lookups == ['a.example']


@pytest.mark.parametrize('is_allowed', [_allow_all, _allow_loopback], ids=['dead', 'forbidden'])
def test_other_addresses_are_tried(
    start_server: _StartServer, names: _Names, request_urls: _Request, is_allowed: t.Callable[[str], bool]
) -> None:
    server = start_server()
    names.answers = [['::1', _LOOPBACK]]

    (response,) = request_urls(f'http://a.example:{server.port}/', is_allowed=is_allowed, allow_http=True)

    assert response.content == b'ok'


def test_unreachable_and_unknown_hosts(names: _Names, request_urls: _Request) -> None:
    with socket.create_server((_LOOPBACK, 0)) as closed:
        port = closed.getsockname()[1]
    with pytest.raises(HttpRequestError):
        request_urls(f'http://a.example:{port}/', is_allowed=_allow_all, allow_http=True)

    names.answers = [['name.invalid']]
    with pytest.raises(HttpRequestError):
        request_urls('https://a.example/')


def test_time_is_shared_between_addresses(clock: Clock) -> None:
    time_share = _TimeShare(9.0, 3)

    assert time_share.take() == 3.0
    assert time_share.take() == 4.5
    clock.advance(2)
    assert time_share.take() == 7.0
    assert _TimeShare(None, 2).take() is None


def test_connection_is_reused(start_server: _StartServer, names: _Names, request_urls: _Request) -> None:
    server = start_server()
    url = f'http://a.example:{server.port}/'

    assert len(request_urls(url, url, is_allowed=_allow_all, allow_http=True)) == 2
    assert server.connections == 1
    assert len(server.requests) == 2


def _send_headers_slowly(connection: socket.socket) -> None:
    """Send headers for several seconds and close the connection, which is another error than a timeout."""
    connection.sendall(b'HTTP/1.1 200 OK\r\nX-Header: ')
    for _ in range(100):
        time.sleep(0.05)
        connection.sendall(b'x')

    connection.close()


@pytest.mark.usefixtures('names')
def test_slow_headers_do_not_outlast_the_timeout(start_server: _StartServer, request_urls: _Request) -> None:
    server = start_server(_send_headers_slowly)

    with pytest.raises(HttpRequestError, match=r'took too long|timed out'):
        request_urls(f'http://a.example:{server.port}/', is_allowed=_allow_all, allow_http=True, timeout=0.3)


def test_slow_proxy_does_not_outlast_the_timeout(
    start_server: _StartServer, names: _Names, request_urls: _Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    proxy = start_server(_send_headers_slowly)
    monkeypatch.setattr('urllib.request.getproxies', urllib.request.getproxies_environment)
    monkeypatch.setenv('HTTP_PROXY', f'http://user:secret@{_LOOPBACK}:{proxy.port}')

    with pytest.raises(HttpRequestError, match=r'took too long|timed out'):
        request_urls('http://a.example/', allow_http=True, timeout=0.3)


def test_proxy_for_plain_http(
    start_server: _StartServer, names: _Names, request_urls: _Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    proxy = start_server()
    monkeypatch.setattr('urllib.request.getproxies', urllib.request.getproxies_environment)
    monkeypatch.setenv('HTTP_PROXY', f'http://user:secret@{_LOOPBACK}:{proxy.port}')

    assert [response.status_code for response in request_urls('http://a.example/', allow_http=True)] == [200]
    assert proxy.requests[0].startswith(b'GET http://a.example/ ')
    assert b'Proxy-Authorization: Basic dXNlcjpzZWNyZXQ=' in proxy.requests[0]


class _TlsStream(httpcore.NetworkStream):
    def __init__(self) -> None:
        self.timeouts: t.List[t.Optional[float]] = []

    @te.override
    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: t.Optional[str] = None,
        timeout: t.Optional[float] = None,
    ) -> httpcore.NetworkStream:
        self.timeouts.append(timeout)
        return self


def test_deadline_limits_the_tls_handshake(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_core._guarded_transport.time.monotonic', lambda: 100.0)
    inner = _TlsStream()
    stream = _DeadlineStream(inner)
    context = ssl.create_default_context()

    with use_deadline(103.0):
        stream.start_tls(context, 'a.example', 60)
        stream.start_tls(context, 'a.example', 2)
    with use_deadline(100.0), pytest.raises(httpcore.ConnectTimeout):
        stream.start_tls(context, 'a.example', 60)

    assert inner.timeouts == [3.0, 2]


def test_outer_deadline_limits_a_request(start_server: _StartServer, names: _Names, request_urls: _Request) -> None:
    server = start_server(_send_headers_slowly)

    now = time.monotonic()
    error = pytest.raises(HttpRequestError, match=r'took too long|timed out')
    with use_deadline(now + 0.3), use_deadline(now + 60), error:
        request_urls(f'http://a.example:{server.port}/', is_allowed=_allow_all, allow_http=True, timeout=60)


def _create_certificate(directory: Path, name: str) -> Path:
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(name), x509.IPAddress(ipaddress.ip_address('192.0.2.1'))]), False
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), True)
        .sign(key, hashes.SHA256())
    )

    path = directory / 'certificate.pem'
    path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        + certificate.public_bytes(serialization.Encoding.PEM)
    )
    return path


def test_certificate_is_checked_against_the_name(
    start_server: _StartServer, names: _Names, request_urls: _Request, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    certificate = _create_certificate(tmp_path, 'good.example')
    monkeypatch.setenv('SSL_CERT_FILE', str(certificate))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate)
    server = start_server(context=context)

    (response,) = request_urls(f'https://good.example:{server.port}/', is_allowed=_allow_all)
    assert response.content == b'ok'

    with pytest.raises(HttpRequestError, match='certificate'):
        request_urls(f'https://other.example:{server.port}/', is_allowed=_allow_all)
    assert len(server.requests) == 1


def _is_direct(host: str) -> bool:
    return host == 'direct.example'


def test_proxy_from_the_environment(
    start_server: _StartServer, names: _Names, request_urls: _Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    proxy = start_server(_refuse)
    monkeypatch.setattr('urllib.request.getproxies', urllib.request.getproxies_environment)
    monkeypatch.setattr('urllib.request.proxy_bypass', _is_direct)
    monkeypatch.setenv('HTTPS_PROXY', f'{_LOOPBACK}:{proxy.port}')

    with pytest.raises(HttpRequestError):
        request_urls('https://a.example/')
    assert proxy.requests[0].startswith(b'CONNECT a.example:443 ')
    assert names.lookups == []

    with pytest.raises(UnsafeUrlError):
        request_urls('https://direct.example/')
    assert proxy.connections == 1


def test_proxy_from_the_environment_is_optional(
    start_server: _StartServer, names: _Names, monkeypatch: pytest.MonkeyPatch
) -> None:
    server, proxy = start_server(), start_server(_refuse)
    monkeypatch.setattr('urllib.request.getproxies', lambda: {'http': f'http://{_LOOPBACK}:{proxy.port}'})
    monkeypatch.setattr('urllib.request.proxy_bypass', _is_direct)
    url = f'http://a.example:{server.port}/'

    for trust_env, status_code in ((True, 403), (False, 200)):
        with httpx.Client(transport=GuardedTransport(_allow_all, trust_env=trust_env)) as client:
            assert client.get(url).status_code == status_code


@pytest.mark.usefixtures('clock')
@pytest.mark.asyncio
async def test_slow_lookup_counts_as_connecting(names: _Names, monkeypatch: pytest.MonkeyPatch) -> None:
    async def look_up(*_: t.Any) -> t.List[t.Any]:
        await asyncio.sleep(10)
        return []

    monkeypatch.setattr(_AsyncBackend, '_look_up', look_up)
    with pytest.raises(httpcore.ConnectTimeout):
        await _AsyncBackend(_allow_all).connect_tcp('a.example', 80, timeout=0.05)


@pytest.mark.asyncio
async def test_slow_lookups_leave_the_threads_of_others(names: _Names, monkeypatch: pytest.MonkeyPatch) -> None:
    may_end = threading.Event()

    def getaddrinfo(*_: object, **__: object) -> t.List[t.Any]:
        may_end.wait()
        return []

    monkeypatch.setattr(socket, 'getaddrinfo', getaddrinfo)
    backend = _AsyncBackend(_allow_all)
    lookups = [asyncio.ensure_future(backend.connect_tcp('a.example', 80, timeout=0.05)) for _ in range(50)]

    try:
        results = await asyncio.gather(*lookups, return_exceptions=True)
        assert {type(result) for result in results} == {httpcore.ConnectTimeout}
        assert await asyncio.wait_for(asyncio.to_thread(lambda: 'free'), 30) == 'free'
    finally:
        may_end.set()


@pytest.mark.asyncio
async def test_clients_share_the_threads_for_lookups(names: _Names) -> None:
    names.answers = [[]]
    backends = [_AsyncBackend(_allow_all) for _ in range(30)]
    for backend in backends:
        with pytest.raises(ForbiddenAddressError):
            await backend.connect_tcp('a.example', 80)

    assert sum(thread.name.startswith('atproto-dns') for thread in threading.enumerate()) <= 16
