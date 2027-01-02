import asyncio
import gzip
import json
import socket
import threading
import typing as t
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
import typing_extensions as te
from atproto_core.did_doc import DidDocument
from atproto_identity.exceptions import DidNotFoundError
from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcResponse, XrpcServer
from atproto_server._nsids import NsidPatterns
from atproto_server.auth import NO_AUTH, AsyncAuth, Auth
from atproto_server.auth.jwt import get_jwt_payload, parse_jwt
from atproto_server.exceptions import AuthRequiredError, RateLimitedError, UpstreamError
from atproto_server.middleware import Cache
from atproto_server.proxy import AsyncServiceProxy, ProxyRule, ProxySigner, ServiceProxy, _RunningCalls
from cryptography.hazmat.primitives.asymmetric import ec

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, call, failing, make_request, read_json, returning

_SERVICE_DID = 'did:web:view.example.com'
_SERVICE = f'{_SERVICE_DID}#view'
_USER = 'did:plc:user'
_NSID = 'app.example.getThing'
_TLS_CONTEXT = httpx.create_ssl_context()
_KEY = ec.generate_private_key(ec.SECP256K1())
_RULES = (ProxyRule(_SERVICE, ['app.example.*']),)
_PARALLEL_CALLS: t.Final = 60
_LONG: t.Final = 60.0

Respond = t.Callable[[httpx.Request], httpx.Response]
KINDS = pytest.mark.parametrize('is_async', [False, True], ids=['sync', 'async'])


@pytest.fixture(autouse=True)
def _one_tls_context(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_core._guarded_transport.httpx.create_ssl_context', lambda: _TLS_CONTEXT)


def _create_document(did: str, endpoint: str, service_id: str = '#view') -> DidDocument:
    if did != _SERVICE_DID:
        raise DidNotFoundError(did)

    other = {'id': '#other', 'type': 'Other', 'serviceEndpoint': 'https://other.example.com'}
    service = {'id': service_id, 'type': 'View', 'serviceEndpoint': endpoint}
    return DidDocument.from_dict({'id': did, 'service': [other, service]})


class Resolver:
    """Knows one DID document."""

    def __init__(self, endpoint: str = 'https://view.example.com', service_id: str = '#view') -> None:
        self.calls: t.List[str] = []
        self._endpoint = endpoint
        self._service_id = service_id

    def ensure_resolve(self, did: str, force_refresh: bool = False) -> DidDocument:
        self.calls.append(did)
        return _create_document(did, self._endpoint, self._service_id)


class AsyncResolver:
    """Knows one DID document."""

    def __init__(self, endpoint: str = 'https://view.example.com', service_id: str = '#view') -> None:
        self.calls: t.List[str] = []
        self._endpoint = endpoint
        self._service_id = service_id

    async def ensure_resolve(self, did: str, force_refresh: bool = False) -> DidDocument:
        self.calls.append(did)
        return _create_document(did, self._endpoint, self._service_id)


def _authenticate(request: XrpcRequest) -> str:
    if request.headers.get('authorization') != 'Bearer user':
        raise AuthRequiredError

    return _USER


class UserAuth(Auth[str]):
    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return _authenticate(request)


class AsyncUserAuth(AsyncAuth[str]):
    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return _authenticate(request)


class Chunks(httpx.SyncByteStream, httpx.AsyncByteStream):
    """Body that tells whether it was closed."""

    def __init__(self, chunks: t.Sequence[t.Union[bytes, Exception]]) -> None:
        self._chunks = chunks
        self.sent = 0
        self.is_closed = False

    @te.override
    def __iter__(self) -> t.Iterator[bytes]:
        for chunk in self._chunks:
            if isinstance(chunk, Exception):
                raise chunk
            self.sent += 1
            yield chunk

    @te.override
    async def __aiter__(self) -> t.AsyncIterator[bytes]:
        for chunk in self:
            yield chunk

    @te.override
    def close(self) -> None:
        self.is_closed = True

    @te.override
    async def aclose(self) -> None:
        self.close()


def _answer(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, headers={'content-type': 'application/json'}, stream=Chunks([b'{}']))


def _create_server(
    is_async: bool,
    respond: Respond = _answer,
    *,
    resolver: t.Union[Resolver, AsyncResolver, None] = None,
    **kwargs: t.Any,
) -> AnyServer:
    options: t.Dict[str, t.Any] = {
        'allow': _RULES,
        'auth': AsyncUserAuth() if is_async else UserAuth(),
        'signer': lambda did: ProxySigner(did, _KEY),
        'resolver': resolver or (AsyncResolver() if is_async else Resolver()),
        **kwargs,
    }
    if is_async:
        async_proxy: AsyncServiceProxy[t.Any] = AsyncServiceProxy(**options)
        async_proxy._transport = httpx.MockTransport(respond)
        return AsyncXrpcServer(proxy=async_proxy)

    proxy: ServiceProxy[t.Any] = ServiceProxy(**options)
    proxy._transport = httpx.MockTransport(respond)
    return XrpcServer(proxy=proxy)


def _call(
    server: AnyServer, nsid: str = _NSID, query: str = '', *, to: str = _SERVICE, **kwargs: t.Any
) -> XrpcResponse:
    headers = {'atproto-proxy': to, 'authorization': 'Bearer user', **kwargs.pop('headers', {})}
    return call(server, nsid, query, headers=headers, **kwargs)


def _close(response: XrpcResponse) -> None:
    body: t.Any = response.body
    closing = body.close()
    if closing is not None:
        asyncio.run(closing)


def _read(response: XrpcResponse) -> bytes:
    """Read a streamed body to its end."""
    body: t.Any = response.body
    if isinstance(body, bytes):
        return body
    if hasattr(body, '__aiter__'):

        async def read() -> bytes:
            return b''.join([chunk async for chunk in body])

        return asyncio.run(read())

    return b''.join(body)


@KINDS
def test_query(is_async: bool) -> None:
    requests: t.List[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _answer(request)

    response = _call(_create_server(is_async, respond), query='uri=at%3A%2F%2Fa&n=1&n=2')

    assert (response.status, _read(response)) == (200, b'{}')
    assert response.headers['content-type'] == 'application/json'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert 'sandbox' in response.headers['content-security-policy']
    assert str(requests[0].url) == f'https://view.example.com/xrpc/{_NSID}?uri=at%3A%2F%2Fa&n=1&n=2'
    assert requests[0].headers['host'] == 'view.example.com'


@KINDS
@pytest.mark.parametrize(('full_audience', 'audience'), [(False, _SERVICE_DID), (True, _SERVICE)])
def test_token(is_async: bool, full_audience: bool, audience: str) -> None:
    tokens: t.List[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        tokens.append(request.headers['authorization'][len('Bearer ') :])
        return _answer(request)

    rule = ProxyRule(_SERVICE, [_NSID], full_audience=full_audience)
    _call(_create_server(is_async, respond, allow=[rule]), 'APP.example.getThing')

    payload = get_jwt_payload(tokens[0])
    assert (payload.iss, payload.aud, payload.lxm) == (_USER, audience, _NSID)
    assert payload.exp is not None


@KINDS
def test_token_names_the_key(is_async: bool) -> None:
    tokens: t.List[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        tokens.append(request.headers['authorization'][len('Bearer ') :])
        return _answer(request)

    _call(_create_server(is_async, respond, signer=ProxySigner(_USER, _KEY, key_id='#my_key')))

    assert parse_jwt(tokens[0])[2]['kid'] == '#my_key'


@KINDS
@pytest.mark.parametrize('signer', [ProxySigner('did:web:me.example.com', _KEY), failing(AttributeError())])
def test_anonymous_calls_are_not_signed(is_async: bool, signer: t.Any) -> None:
    seen: t.List[httpx.Headers] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return _answer(request)

    server = _create_server(is_async, respond, auth=NO_AUTH, signer=signer)

    assert _call(server).status == 200
    assert 'authorization' not in seen[0]


@KINDS
def test_request_headers(is_async: bool) -> None:
    seen: t.List[httpx.Headers] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return _answer(request)

    passed = {'accept-language': 'en', 'atproto-accept-labelers': 'did:plc:a', 'x-atproto-test': '1'}
    dropped = {'cookie': 'a=b', 'dpop': 'proof', 'x-forwarded-for': '127.0.0.1', 'forwarded': 'for=1', 'x-api-key': '1'}
    _call(_create_server(is_async, respond), headers={**passed, **dropped})

    names = {'host', 'authorization', 'accept-encoding'}
    assert set(seen[0]) == {*passed, *names}
    assert seen[0]['accept-encoding'] == 'identity'
    assert seen[0]['authorization'] != 'Bearer user'


@KINDS
def test_response_headers(is_async: bool) -> None:
    kept = {'atproto-repo-rev': '1', 'content-language': 'en', 'content-encoding': 'gzip', 'retry-after': '5'}
    dropped = {'set-cookie': 'a=b', 'access-control-allow-origin': '*', 'location': '/', 'server': 'x'}

    def respond(_: httpx.Request) -> httpx.Response:
        response = httpx.Response(200, headers={**kept, **dropped}, stream=Chunks([b'raw gzip']))
        response.headers['atproto-content-labelers'] = 'é'
        return response

    response = _call(_create_server(is_async, respond), headers={'accept-encoding': 'gzip'})

    assert _read(response) == b'raw gzip'
    assert kept.items() <= dict(response.headers.multi_items()).items()
    assert not {*dropped, 'atproto-content-labelers'} & {name for name, _ in response.headers.multi_items()}
    assert response.headers['content-type'] == 'application/octet-stream'


@KINDS
def test_answer_varies_by_what_is_forwarded(is_async: bool) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={'vary': 'X-Own, Accept-Language'}, stream=Chunks([b'{}']))

    server = _create_server(is_async, respond, auth=NO_AUTH)
    server.middleware(Cache(60))
    request = make_request(_NSID, headers={'atproto-proxy': _SERVICE, 'x-atproto-test': '1'}, is_async=is_async)
    answer: t.Any = server.handle(request)
    response = asyncio.run(answer) if is_async else answer

    assert response.headers['cache-control'] == 'public, max-age=60'
    names = [name.strip().lower() for name in response.headers['vary'].split(',')]
    assert sorted(names) == [
        'accept-encoding',
        'accept-language',
        'atproto-accept-labelers',
        'atproto-proxy',
        'authorization',
        'cookie',
        'x-atproto-test',
        'x-bsky-topics',
        'x-own',
    ]


@KINDS
def test_procedure(is_async: bool) -> None:
    received: t.List[t.Tuple[bytes, httpx.Headers]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        received.append((b''.join(t.cast('t.Iterable[bytes]', request.stream)), request.headers))
        return _answer(request)

    async def respond_async(request: httpx.Request) -> httpx.Response:
        received.append((await request.aread(), request.headers))
        return _answer(request)

    headers = {'content-type': 'image/png', 'content-length': '4'}
    server = _create_server(is_async, t.cast('Respond', respond_async) if is_async else respond)
    response = _call(server, method='POST', body=b'data', headers=headers)

    body, sent_headers = received[0]
    assert (response.status, body) == (200, b'data')
    assert (sent_headers['content-type'], sent_headers['content-length']) == ('image/png', '4')
    assert 'transfer-encoding' not in sent_headers


@KINDS
@pytest.mark.parametrize('body', [b'', b'data'])
def test_procedure_without_a_declared_length(is_async: bool, body: bytes) -> None:
    received: t.List[t.Tuple[bytes, httpx.Headers]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        received.append((b''.join(t.cast('t.Iterable[bytes]', request.stream)), request.headers))
        return _answer(request)

    async def respond_async(request: httpx.Request) -> httpx.Response:
        received.append((await request.aread(), request.headers))
        return _answer(request)

    server = _create_server(is_async, t.cast('Respond', respond_async) if is_async else respond)
    assert _call(server, method='POST', body=body).status == 200

    content, headers = received[0]
    assert content == body
    assert (headers.get('content-length'), headers.get('transfer-encoding')) == (
        (None, 'chunked') if body else ('0', None)
    )


@KINDS
def test_length_of_a_chunked_request_is_dropped(is_async: bool) -> None:
    received: t.List[httpx.Headers] = []

    def respond(request: httpx.Request) -> httpx.Response:
        received.append(request.headers)
        return _answer(request)

    headers = {'content-type': 'image/png', 'content-length': '4', 'transfer-encoding': 'chunked'}
    _call(_create_server(is_async, respond), method='POST', body=b'data', headers=headers)

    assert 'content-length' not in received[0]
    assert received[0]['transfer-encoding'] == 'chunked'


@KINDS
def test_length_of_a_chunked_response_is_dropped(is_async: bool) -> None:
    headers = {'content-length': '1', 'transfer-encoding': 'chunked'}
    response = _call(
        _create_server(is_async, lambda _: httpx.Response(200, headers=headers, stream=Chunks([b'1HTTP/1.1 200 OK'])))
    )

    assert response.status == 200
    assert 'content-length' not in response.headers


@KINDS
@pytest.mark.parametrize('name', ['atproto-repo-rev', 'content-type'])
def test_header_with_a_control_character_is_dropped(is_async: bool, name: str) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={name: 'a/\x01b'}, stream=Chunks([b'{}']))

    response = _call(_create_server(is_async, respond))

    assert response.status == 200
    assert '\x01' not in str(response.headers.multi_items())


@KINDS
def test_registered_methods_are_served_here(is_async: bool) -> None:
    server = _create_server(is_async)
    server.add(lexicons.DOWNLOAD, returning(b'local'), auth=NO_AUTH)

    assert _call(server, 'com.example.download', 'kind=bytes').body == b'local'


@pytest.mark.parametrize('server_type', [XrpcServer, AsyncXrpcServer])
def test_without_a_proxy(server_type: t.Any) -> None:
    response = _call(server_type())

    assert response.status == 501
    assert 'atproto-proxy' in read_json(response)['message']


@KINDS
@pytest.mark.parametrize(
    'service',
    [
        _SERVICE_DID,
        f'{_SERVICE_DID}#',
        '#view',
        'view',
        f'{_SERVICE}#view',
        f' {_SERVICE}',
        f'{_SERVICE_DID}# view',
        '',
    ],
)
def test_malformed_header(is_async: bool, service: str) -> None:
    response = _call(_create_server(is_async, allow=[ProxyRule('*', ['*'])]), to=service)

    assert (response.status, read_json(response)['error']) == (400, 'InvalidRequest')


@KINDS
@pytest.mark.parametrize(
    ('nsid', 'service'),
    [
        ('app.other.getThing', _SERVICE),
        ('app.examples.getThing', _SERVICE),
        (_NSID, f'{_SERVICE_DID}#other'),
        (_NSID, 'did:web:other.example.com#view'),
    ],
)
def test_calls_outside_of_the_rules(is_async: bool, nsid: str, service: str) -> None:
    resolver = AsyncResolver() if is_async else Resolver()
    response = _call(_create_server(is_async, resolver=resolver), nsid, to=service)

    assert response.status == 403
    assert not resolver.calls


@KINDS
@pytest.mark.parametrize(
    'nsid',
    [
        'com.atproto.server.getSession',
        'com.atproto.server.deleteSession',
        'COM.atproto.SERVER.getServiceAuth',
        'com.atproto.server.GETSESSION',
        'com.atproto.identity.requestPlcOperationSignature',
        'com.atproto.identity.signPlcOperation',
        'com.atproto.identity.submitPlcOperation',
        'com.atproto.identity.updateHandle',
        'com.atproto.admin.sendEmail',
    ],
)
def test_protected_methods(is_async: bool, nsid: str) -> None:
    response = _call(_create_server(is_async, allow=[ProxyRule('*', ['*'])]), nsid, method='POST')

    assert response.status == 403


@KINDS
def test_caller_is_checked_first(is_async: bool) -> None:
    resolver = AsyncResolver() if is_async else Resolver()
    response = _call(_create_server(is_async, resolver=resolver), headers={'authorization': ''})

    assert response.status == 401
    assert not resolver.calls


@KINDS
def test_other_http_methods(is_async: bool) -> None:
    assert _call(_create_server(is_async), method='DELETE').status == 405


@KINDS
@pytest.mark.parametrize(
    'endpoint',
    [
        'http://view.example.com',
        'https://127.0.0.1',
        'https://localhost',
        'https://169.254.169.254/latest',
        'ftp://a.b',
    ],
)
def test_unsafe_endpoint(is_async: bool, endpoint: str) -> None:
    resolver = AsyncResolver(endpoint) if is_async else Resolver(endpoint)

    assert _call(_create_server(is_async, resolver=resolver)).status == 400


@pytest.fixture
def listener() -> t.Iterator[socket.socket]:
    """Port of this machine that must not get a connection."""
    with socket.create_server(('127.0.0.1', 0)) as listener:
        listener.setblocking(False)
        yield listener


@KINDS
@pytest.mark.parametrize('has_private_service', [False, True])
def test_unsafe_address_of_a_public_name(
    is_async: bool, has_private_service: bool, listener: socket.socket, monkeypatch: pytest.MonkeyPatch
) -> None:
    address = listener.getsockname()
    found = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', address)]
    endpoint = f'https://view.example.com:{address[1]}'
    private = ProxyRule('did:web:private.example.com#app', ['*'], url='http://127.0.0.1:1')
    kind: t.Any = AsyncServiceProxy if is_async else ServiceProxy
    server = _create_server(is_async)
    server.proxy = kind(
        allow=[*_RULES, private] if has_private_service else _RULES,
        auth=NO_AUTH,
        signer=ProxySigner(_USER, _KEY),
        resolver=AsyncResolver(endpoint) if is_async else Resolver(endpoint),
        timeout=1,
    )

    def find(*_: object, **__: object) -> object:
        return found

    monkeypatch.setattr('atproto_core._guarded_transport.socket.getaddrinfo', find)
    response = _call(server)

    assert response.status == 502
    assert '127.0.0.1' not in str(read_json(response))
    with pytest.raises(BlockingIOError):
        listener.accept()


@KINDS
@pytest.mark.parametrize('service_id', ['#view', _SERVICE])
def test_service_is_found_by_its_id(is_async: bool, service_id: str) -> None:
    hosts: t.List[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return _answer(request)

    endpoint = 'https://view.example.com'
    resolver = AsyncResolver(endpoint, service_id) if is_async else Resolver(endpoint, service_id)

    assert _call(_create_server(is_async, respond, resolver=resolver)).status == 200
    assert hosts == ['view.example.com']


@KINDS
def test_unknown_did(is_async: bool) -> None:
    server = _create_server(is_async, allow=[ProxyRule('*#view', ['*'])])

    assert _call(server, to='did:web:unknown.example.com#view').status == 400


@KINDS
def test_too_many_unknown_services(is_async: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_server.proxy._LOOKUPS_PER_MINUTE', 1)
    server = _create_server(is_async, allow=[ProxyRule('*#view', ['*'])])

    assert _call(server).status == 200
    response = _call(server, to='did:web:unknown.example.com#view')
    assert (response.status, response.headers['retry-after']) == (429, '1')
    assert read_json(response)['message'] == 'Too many unknown services'
    assert _call(server).status == 200


@KINDS
@pytest.mark.parametrize('status', [101, 301, 304, 500, 503])
def test_failures_of_the_service(is_async: bool, status: int) -> None:
    body = Chunks([b'{"error": "Secret", "message": "secret"}'])
    response = _call(_create_server(is_async, lambda _: httpx.Response(status, stream=body)))

    assert response.status == 502
    assert read_json(response) == {'error': UpstreamError.default_error, 'message': UpstreamError.default_message}
    assert body.is_closed


@KINDS
@pytest.mark.parametrize('error', [httpx.ConnectError('secret'), httpx.ReadTimeout('secret')])
def test_unreachable_service(is_async: bool, error: Exception) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        raise error

    response = _call(_create_server(is_async, respond))

    assert response.status == 502
    assert 'secret' not in str(read_json(response))


@KINDS
@pytest.mark.parametrize(
    ('content', 'expected'),
    [
        (b'{"error": "NotFound", "message": "No such thing"}', ('NotFound', 'No such thing')),
        (b'{"error": 1}', (UpstreamError.default_error, 'The service refused the request')),
        (b'<html>', (UpstreamError.default_error, 'The service refused the request')),
        pytest.param(b'[' * 50_000, (UpstreamError.default_error, 'The service refused the request'), id='deep'),
    ],
)
def test_errors_of_the_caller(is_async: bool, content: bytes, expected: t.Tuple[str, str]) -> None:
    body = Chunks([content])
    headers = {'retry-after': '7', 'www-authenticate': 'Bearer', 'set-cookie': 'a=b'}
    response = _call(_create_server(is_async, lambda _: httpx.Response(429, headers=headers, stream=body)))

    assert response.status == 429
    assert read_json(response) == {'error': expected[0], 'message': expected[1]}
    assert response.headers['retry-after'] == '7'
    assert 'www-authenticate' not in response.headers
    assert 'set-cookie' not in response.headers
    assert body.is_closed


@KINDS
@pytest.mark.parametrize(
    ('encoding', 'compress'), [('gzip', gzip.compress), ('GZIP', gzip.compress), ('deflate', zlib.compress)]
)
def test_compressed_error(is_async: bool, encoding: str, compress: t.Callable[[bytes], bytes]) -> None:
    body = compress(b'{"error": "NotFound", "message": "No such thing"}')
    response = _call(
        _create_server(
            is_async, lambda _: httpx.Response(400, headers={'content-encoding': encoding}, stream=Chunks([body]))
        ),
        headers={'accept-encoding': 'gzip'},
    )

    assert response.status == 400
    assert read_json(response) == {'error': 'NotFound', 'message': 'No such thing'}
    assert 'content-encoding' not in response.headers


@KINDS
@pytest.mark.parametrize('is_compressed', [False, True])
def test_compressed_error_that_cannot_be_read(is_async: bool, is_compressed: bool) -> None:
    content = b'{"error": "Big", "message": "' + b'a' * 70_000 + b'"}'
    content = gzip.compress(content) if is_compressed else b'{"error": "Big"}'
    response = _call(
        _create_server(
            is_async, lambda _: httpx.Response(400, headers={'content-encoding': 'gzip'}, stream=Chunks([content]))
        )
    )

    assert (response.status, read_json(response)['error']) == (400, UpstreamError.default_error)


@KINDS
def test_size_of_an_error(is_async: bool) -> None:
    body = Chunks([b'a' * 40_000, b'a' * 40_000, b'rest'])

    assert _call(_create_server(is_async, lambda _: httpx.Response(400, stream=body))).status == 502
    assert (body.sent, body.is_closed) == (2, True)


_ANY_VIEW: t.Final = (ProxyRule('*#view', ['*']),)


@KINDS
def test_running_calls_of_one_service(is_async: bool) -> None:
    server = _create_server(
        is_async,
        lambda _: httpx.Response(200, stream=Chunks([b'1', b'2'])),
        allow=_ANY_VIEW,
        max_calls_per_service=2,
    )
    first, second, third = (_call(server) for _ in range(3))

    assert [first.status, second.status, third.status] == [200, 200, 429]
    assert third.headers['retry-after'] == '1'

    for _ in range(2):
        _close(first)
    assert [_call(server).status for _ in range(2)] == [200, 429]


@KINDS
@pytest.mark.parametrize('kind', ['error', 'broken', 'unreachable'])
def test_failed_calls_are_not_running(is_async: bool, kind: str) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        if kind == 'unreachable':
            raise httpx.ConnectError('refused')

        return httpx.Response(400 if kind == 'error' else 200, stream=Chunks([httpx.ReadError('reset')]))

    server = _create_server(is_async, respond, allow=_ANY_VIEW, max_calls_per_service=1)

    assert [_call(server).status for _ in range(3)] == [502] * 3


def test_running_calls_are_counted_per_service() -> None:
    calls = _RunningCalls(2, 4)
    leave = calls.enter('did:web:A.example.com')
    calls.enter('did:web:a.example.com')
    calls.enter('did:web:b.example.com')

    with pytest.raises(RateLimitedError):
        calls.enter('did:web:a.example.com')

    for _ in range(2):
        leave()
    calls.enter('did:web:a.example.com')
    with pytest.raises(RateLimitedError):
        calls.enter('did:web:a.example.com')

    calls.enter('did:web:c.example.com')
    with pytest.raises(RateLimitedError):
        calls.enter('did:web:d.example.com')


@pytest.mark.parametrize('limit', [0, 51])
def test_limit_of_calls_is_checked(limit: int) -> None:
    with pytest.raises(ValueError, match='max_calls_per_service'):
        ServiceProxy(allow=_RULES, auth=NO_AUTH, signer=ProxySigner(_USER, _KEY), max_calls_per_service=limit)


def test_namespace_ends_with_a_dot() -> None:
    assert 'app.bskyevil.getThing' not in NsidPatterns(['app.bsky.*'])


@KINDS
@pytest.mark.parametrize('status', [200, 400])
def test_declared_size(is_async: bool, status: int) -> None:
    body = Chunks([b'a'])

    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers={'content-length': '100000'}, stream=body)

    assert _call(_create_server(is_async, respond, max_response_size=10)).status == 502
    assert (body.sent, body.is_closed) == (0, True)


@KINDS
@pytest.mark.parametrize('last', [b'12345678', httpx.ReadError('reset')])
def test_response_that_breaks_off(is_async: bool, last: t.Union[bytes, Exception]) -> None:
    body = Chunks([b'12345', last, b'rest'])
    server = _create_server(is_async, lambda _: httpx.Response(200, stream=body), max_response_size=10)

    async def read_async() -> None:
        headers = {'atproto-proxy': _SERVICE, 'authorization': 'Bearer user'}
        response = await t.cast('AsyncXrpcServer[t.Any]', server).handle(
            make_request(_NSID, headers=headers, is_async=True)
        )
        stream: t.Any = response.body
        try:
            async for _ in stream:
                pass
        finally:
            await stream.close()

    def read() -> None:
        stream: t.Any = _call(server).body
        try:
            for _ in stream:
                pass
        finally:
            stream.close()

    with pytest.raises(Exception, match=r'too large|broke off'):
        asyncio.run(read_async()) if is_async else read()

    assert body.is_closed
    assert body.sent < 3


@KINDS
def test_nothing_is_read_ahead(is_async: bool) -> None:
    body = Chunks([b'1', b'2', b'3'])
    _call(_create_server(is_async, lambda _: httpx.Response(200, stream=body)))

    assert body.sent == 1


@KINDS
def test_head(is_async: bool) -> None:
    body = Chunks([])
    response = _call(
        _create_server(is_async, lambda _: httpx.Response(200, headers={'content-length': '5'}, stream=body)),
        method='HEAD',
    )

    assert (response.status, response.body, response.headers['content-length']) == (200, b'', '5')
    assert body.is_closed


@KINDS
@pytest.mark.parametrize('query', ['a=b c', 'a=\r\nx: y', 'a=é'])
def test_malformed_query(is_async: bool, query: str) -> None:
    assert _call(_create_server(is_async), query=query).status == 400


@KINDS
def test_middleware_sees_forwarded_calls(is_async: bool) -> None:
    server = _create_server(is_async)
    seen: t.List[str] = []

    def middleware(ctx: t.Any, call_next: t.Any) -> t.Any:
        seen.append(ctx.method.nsid)
        return call_next(ctx)

    async def async_middleware(ctx: t.Any, call_next: t.Any) -> t.Any:
        return await middleware(ctx, call_next)

    chosen: t.Any = async_middleware if is_async else middleware
    server.middleware(chosen)

    assert _call(server).status == 200
    assert seen == [_NSID]


@KINDS
def test_signer_may_refuse(is_async: bool) -> None:
    def refuse(_: str) -> ProxySigner:
        raise AuthRequiredError('No key')

    assert _call(_create_server(is_async, signer=refuse)).status == 401


def test_cancellation_closes_the_connection() -> None:
    is_cancelled: t.List[bool] = []
    is_waiting: t.List[asyncio.Event] = []

    async def respond(_: httpx.Request) -> httpx.Response:
        is_waiting[0].set()
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            is_cancelled.append(True)
            raise
        return _answer(_)

    async def run() -> None:
        is_waiting.append(asyncio.Event())
        server = t.cast('AsyncXrpcServer[t.Any]', _create_server(True, t.cast('Respond', respond)))
        headers = {'atproto-proxy': _SERVICE, 'authorization': 'Bearer user'}
        task = asyncio.create_task(server.handle(make_request(_NSID, headers=headers, is_async=True)))
        await asyncio.wait_for(is_waiting[0].wait(), 30)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())
    assert is_cancelled == [True]


@pytest.mark.usefixtures('clock')
def test_unread_response_is_closed_in_time() -> None:
    chunks = Chunks([b'a', b'b'])

    async def run() -> None:
        server = t.cast(
            'AsyncXrpcServer[t.Any]',
            _create_server(
                True, lambda _: httpx.Response(200, stream=chunks), allow=[ProxyRule('*', ['*'])], max_duration=5
            ),
        )
        headers = {'atproto-proxy': _SERVICE, 'authorization': 'Bearer user'}
        response = await server.handle(make_request(_NSID, headers=headers, is_async=True))
        body: t.Any = response.body
        proxy: t.Any = server.proxy
        assert await body.__anext__() == b'a'
        assert proxy._calls._total == 1

        await asyncio.sleep(6)
        assert chunks.is_closed
        assert proxy._calls._total == 0
        with pytest.raises(UpstreamError):
            await body.__anext__()

    asyncio.run(run())


def test_response_that_expires_while_it_is_read_is_an_error() -> None:
    body: t.Any = None

    class LateChunks(Chunks):
        @te.override
        async def __aiter__(self) -> t.AsyncIterator[bytes]:
            yield b'first'
            body._chunks._expire()
            yield b'late'

    async def run() -> None:
        nonlocal body
        server = t.cast(
            'AsyncXrpcServer[t.Any]', _create_server(True, lambda _: httpx.Response(200, stream=LateChunks([])))
        )
        headers = {'atproto-proxy': _SERVICE, 'authorization': 'Bearer user'}
        response = await server.handle(make_request(_NSID, headers=headers, is_async=True))
        body = t.cast('t.Any', response.body)
        assert await body.__anext__() == b'first'
        with pytest.raises(UpstreamError, match='too long'):
            await body.__anext__()
        await body.close()

    asyncio.run(run())


@KINDS
def test_length_of_an_answer_without_a_body_is_dropped(is_async: bool) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(204, headers={'content-length': '10'}, stream=Chunks([]))

    response = _call(_create_server(is_async, respond))
    assert 'content-length' not in response.headers
    assert _read(response) == b''


class _Service(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self) -> None:
        super().__init__(('127.0.0.1', 0), _Handler)
        self.may_answer = threading.Event()
        self.hanging = threading.Semaphore(0)
        self.everyone = threading.Barrier(_PARALLEL_CALLS)

    @te.override
    def handle_error(self, request: object, client_address: object) -> None:
        """Nothing to do: the proxy may hang up first."""


class _Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self) -> None:
        assert isinstance(self.server, _Service)
        if 'hang' in self.path:
            self.server.hanging.release()
            self.server.may_answer.wait(_LONG)
        if 'meet' in self.path:
            self.server.everyone.wait(_LONG)
        if 'slow' in self.path:
            self.server.may_answer.wait()

        self._send(self.path.encode(), self.server.may_answer if 'stall' in self.path else None)

    def do_POST(self) -> None:
        self._send(self.rfile.read(int(self.headers['content-length'])))

    def _send(self, body: bytes, may_send_body: t.Optional[threading.Event] = None) -> None:
        self.send_response(200)
        self.send_header('content-length', str(len(body)))
        self.end_headers()
        if may_send_body is not None:
            may_send_body.wait()
        self.wfile.write(body)

    @te.override
    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def _running_service() -> t.Generator[str, None, None]:
    with _serve(_Service()) as url:
        yield url


@contextmanager
def _serve(service: _Service) -> t.Generator[str, None, None]:
    thread = threading.Thread(target=service.serve_forever, kwargs={'poll_interval': 0.01})
    thread.start()
    try:
        yield f'http://127.0.0.1:{service.server_port}'
    finally:
        service.may_answer.set()
        service.shutdown()
        thread.join()
        service.server_close()


def _exchange(server: AnyServer, *args: t.Any, **kwargs: t.Any) -> t.Tuple[int, bytes]:
    """Call and read the response in one event loop."""
    if not isinstance(server, AsyncXrpcServer):
        response = _call(server, *args, **kwargs)
        return response.status, _read(response)

    async def exchange() -> t.Tuple[int, bytes]:
        headers = {'atproto-proxy': _SERVICE, 'authorization': 'Bearer user', **kwargs.pop('headers', {})}
        response = await server.handle(make_request(*args, headers=headers, is_async=True, **kwargs))
        body: t.Any = response.body
        content = body if isinstance(body, bytes) else b''.join([chunk async for chunk in body])
        assert isinstance(server.proxy, AsyncServiceProxy)
        await server.proxy.close()
        return response.status, content

    return asyncio.run(exchange())


@KINDS
def test_over_a_socket(is_async: bool) -> None:
    body = b'x' * 300_000
    with _running_service() as url:
        rules = [ProxyRule(_SERVICE, ['*'], url=url)]
        query = _exchange(_create_server(is_async, allow=rules), _NSID, 'a=%20b')
        headers = {'content-length': str(len(body))}
        procedure = _exchange(_create_server(is_async, allow=rules), _NSID, method='POST', body=body, headers=headers)

    assert query == (200, f'/xrpc/{_NSID}?a=%20b'.encode())
    assert procedure == (200, body)


@KINDS
@pytest.mark.parametrize('query', ['slow=1', 'stall=1'])
@pytest.mark.parametrize('limit', [{'timeout': 0.2}, {'max_duration': 0.5}])
def test_time_limits(is_async: bool, limit: t.Dict[str, t.Any], query: str) -> None:
    with _running_service() as url:
        server = _create_server(is_async, allow=[ProxyRule(_SERVICE, ['*'], url=url)], **limit)
        status, body = _exchange(server, _NSID, query)

    assert status == 502
    assert '127.0.0.1' not in json.dumps(body.decode())


def _create_any_document(did: str, url: str) -> DidDocument:
    service = {'id': '#view', 'type': 'View', 'serviceEndpoint': url}
    return DidDocument.from_dict({'id': did, 'service': [service]})


class _AnyResolver:
    """Finds every service at one address."""

    def __init__(self, url: str) -> None:
        self._url = url

    def ensure_resolve(self, did: str, force_refresh: bool = False) -> DidDocument:
        return _create_any_document(did, self._url)


class _AsyncAnyResolver:
    """Finds every service at one address."""

    def __init__(self, url: str) -> None:
        self._url = url

    async def ensure_resolve(self, did: str, force_refresh: bool = False) -> DidDocument:
        return _create_any_document(did, self._url)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> t.Iterator[t.Tuple[_Service, str]]:
    """Service that is reached like one with a DID document."""
    monkeypatch.setattr('atproto_server.proxy.is_safe_url', returning(True))
    monkeypatch.setattr('atproto_server.proxy.is_public_address', returning(True))
    service = _Service()
    with _serve(service) as url:
        yield service, url


def _create_open_server(is_async: bool, url: str) -> AnyServer:
    """Create a server with one named service and all the others, which use the same connections."""
    server = _create_server(is_async)
    kind: t.Any = AsyncServiceProxy if is_async else ServiceProxy
    server.proxy = kind(
        allow=[*_RULES, *_ANY_VIEW],
        auth=NO_AUTH,
        signer=ProxySigner(_USER, _KEY),
        resolver=_AsyncAnyResolver(url) if is_async else _AnyResolver(url),
    )
    return server


async def _get_status(server: AnyServer, query: str, to: str, executor: ThreadPoolExecutor) -> int:
    """Call in parallel with others, and read the response."""
    if not isinstance(server, AsyncXrpcServer):

        def exchange() -> int:
            response = _call(server, query=query, to=to)
            _read(response)
            if not isinstance(response.body, bytes):
                _close(response)
            return response.status

        return await asyncio.get_running_loop().run_in_executor(executor, exchange)

    response = await server.handle(make_request(_NSID, query, headers={'atproto-proxy': to}, is_async=True))
    body: t.Any = response.body
    if not isinstance(body, bytes):
        async for _ in body:
            pass
        await body.close()
    return response.status


async def _close_proxy(server: AnyServer) -> None:
    proxy: t.Any = server.proxy
    closing = proxy.close()
    if closing is not None:
        await closing


@KINDS
def test_named_service_has_no_limit(is_async: bool, service: t.Tuple[_Service, str]) -> None:
    server = _create_open_server(is_async, service[1])

    async def run() -> t.List[int]:
        with ThreadPoolExecutor(_PARALLEL_CALLS) as executor:
            calls = [_get_status(server, 'meet=1', _SERVICE, executor) for _ in range(_PARALLEL_CALLS)]
            statuses = await asyncio.gather(*calls)
        await _close_proxy(server)
        return statuses

    assert asyncio.run(run()) == [200] * _PARALLEL_CALLS


@KINDS
@pytest.mark.parametrize(('services', 'hanging'), [(1, 10), (120, 50)])
def test_hanging_services_leave_the_named_one_working(
    is_async: bool, services: int, hanging: int, service: t.Tuple[_Service, str]
) -> None:
    target, url = service
    server = _create_open_server(is_async, url)

    async def run() -> t.Tuple[int, t.List[int]]:
        with ThreadPoolExecutor(130) as executor:
            names = [f'did:web:n{number % services}.example.com#view' for number in range(120)]
            calls = [asyncio.ensure_future(_get_status(server, 'hang=1', name, executor)) for name in names]
            try:
                for _ in range(hanging):
                    assert await asyncio.to_thread(target.hanging.acquire, timeout=_LONG)
                while sum(call.done() for call in calls) < len(calls) - hanging:
                    await asyncio.wait([call for call in calls if not call.done()], return_when=asyncio.FIRST_COMPLETED)
                named = await _get_status(server, '', _SERVICE, executor)
            finally:
                target.may_answer.set()
                statuses = await asyncio.gather(*calls)
        await _close_proxy(server)
        return named, statuses

    named, statuses = asyncio.run(run())
    assert named == 200
    assert statuses.count(429) == 120 - hanging


@pytest.mark.parametrize(
    'arguments',
    [
        {'service': _SERVICE_DID, 'methods': ['*']},
        {'service': '*#', 'methods': ['*']},
        {'service': 'example.com#view', 'methods': ['*']},
        {'service': _SERVICE, 'methods': []},
        {'service': _SERVICE, 'methods': 'app.example.getThing'},
        {'service': _SERVICE, 'methods': ['app.example*']},
        {'service': _SERVICE, 'methods': ['*'], 'url': 'https://example.com/path'},
        {'service': _SERVICE, 'methods': ['*'], 'url': 'ftp://example.com'},
        {'service': '*', 'methods': ['*'], 'url': 'https://example.com'},
        {'service': '*#view', 'methods': ['*'], 'url': 'https://example.com'},
    ],
)
def test_malformed_rules(arguments: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValueError, match=r'service|url|Methods|NSID'):
        ProxyRule(**arguments)


@pytest.mark.parametrize('url', ['https://example.com:443', 'http://example.com:80'])
def test_default_port_of_a_rule(url: str) -> None:
    with pytest.raises(ValueError, match='default port'):
        ProxyRule(_SERVICE, ['*'], url=url)


def test_rules_are_required() -> None:
    with pytest.raises(ValueError, match='allow'):
        ServiceProxy(allow=[], auth=NO_AUTH, signer=ProxySigner(_USER, _KEY))


class _ClosedTransport(httpx.MockTransport):
    def __init__(self) -> None:
        super().__init__(_answer)
        self.is_closed = False

    @te.override
    def close(self) -> None:
        self.is_closed = True

    @te.override
    async def aclose(self) -> None:
        self.is_closed = True


@KINDS
def test_close(is_async: bool) -> None:
    server = _create_server(is_async, allow=[ProxyRule(_SERVICE, ['*'], url='http://127.0.0.1:1')])
    proxy: t.Any = server.proxy
    proxy._transport, proxy._private_transport = transports = _ClosedTransport(), _ClosedTransport()
    asyncio.run(_close_proxy(server))

    assert [transport.is_closed for transport in transports] == [True, True]


def test_kinds_are_not_mixed() -> None:
    proxy: t.Any = ServiceProxy(allow=_RULES, auth=NO_AUTH, signer=ProxySigner(_USER, _KEY))
    with pytest.raises(TypeError):
        AsyncXrpcServer(proxy=proxy)


def test_key_is_not_shown() -> None:
    assert 'EllipticCurve' not in repr(ProxySigner(_USER, _KEY))
