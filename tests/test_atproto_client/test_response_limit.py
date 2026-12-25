import gzip
import typing as t
import zlib

import httpx
import pytest
import typing_extensions as te
from atproto_client import AsyncClient, Client, models
from atproto_client.exceptions import NetworkError, ResponseTooLargeError, UnauthorizedError
from atproto_client.request import AsyncRequest, Request
from atproto_oauth import AsyncOAuthClient, OAuthClient

from tests.test_atproto_oauth.fake_server import (
    HANDLE,
    FakeServer,
    async_fake_id_resolver,
    fake_id_resolver,
)
from tests.test_atproto_oauth.fake_server import PDS as OAUTH_PDS

PDS = 'https://pds.example.com'
LIMIT = 1000


class _FakeSession:
    did = 'did:plc:abc'
    pds_endpoint = PDS
    httpx_auth = httpx.Auth()


class _Body(httpx.SyncByteStream, httpx.AsyncByteStream):
    """Body that arrives in parts and knows how many of them were read."""

    def __init__(self, chunks: t.Iterable[bytes]) -> None:
        self._chunks = chunks
        self.read_count = 0
        self.is_closed = False

    @te.override
    def __iter__(self) -> t.Iterator[bytes]:
        for chunk in self._chunks:
            self.read_count += 1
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
        self.is_closed = True


class _Server:
    def __init__(
        self,
        body: _Body,
        encoding: t.Optional[str] = None,
        status: int = 200,
        content_type: str = 'application/octet-stream',
    ) -> None:
        self.body = body
        self._headers = {'content-type': content_type}
        if encoding is not None:
            self._headers['content-encoding'] = encoding

        self._status = status
        self.requests: t.List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self._status, headers=self._headers, stream=self.body)


def _make_client(server: t.Callable[[httpx.Request], httpx.Response], **kwargs: t.Any) -> Client:
    client = Client(request=Request(transport=httpx.MockTransport(server)))
    client.login_oauth(_FakeSession(), **kwargs)
    return client


async def _make_async_client(server: _Server, **kwargs: t.Any) -> AsyncClient:
    client = AsyncClient(request=AsyncRequest(transport=httpx.MockTransport(server)))
    await client.login_oauth(_FakeSession(), **kwargs)
    return client


def _get(client: Client) -> t.Optional[bytes]:
    return client.request.get(f'{PDS}/xrpc/com.example.get').body


def test_endless_answer_is_abandoned() -> None:
    body = _Body(b'a' * 100 for _ in range(1000))
    client = _make_client(_Server(body), max_response_size=LIMIT)

    with pytest.raises(ResponseTooLargeError, match='larger than 1000 bytes') as error:
        _get(client)

    assert error.value.max_size == LIMIT
    assert body.read_count == 11
    assert body.is_closed


@pytest.mark.asyncio
async def test_endless_answer_is_abandoned_async() -> None:
    body = _Body(b'a' * 100 for _ in range(1000))
    client = await _make_async_client(_Server(body), max_response_size=LIMIT)

    with pytest.raises(ResponseTooLargeError):
        await client.request.get(f'{PDS}/xrpc/com.example.get')

    assert body.read_count == 11
    assert body.is_closed


def test_compressed_answer_is_counted_decompressed() -> None:
    client = _make_client(_Server(_Body([gzip.compress(b'a' * (LIMIT + 1))]), 'gzip'), max_response_size=LIMIT)

    with pytest.raises(ResponseTooLargeError):
        _get(client)


def test_only_the_limit_is_decompressed(monkeypatch: pytest.MonkeyPatch) -> None:
    sizes: t.List[int] = []
    create = zlib.decompressobj

    class _Recorder:
        def __init__(self, window_bits: int) -> None:
            self._decompressor = create(window_bits)

        def decompress(self, data: bytes, max_length: int = 0) -> bytes:
            result = self._decompressor.decompress(data, max_length)
            sizes.append(len(result))
            return result

    bomb = gzip.compress(b'a' * 10_000_000)
    monkeypatch.setattr(zlib, 'decompressobj', _Recorder)

    with pytest.raises(ResponseTooLargeError):
        _get(_make_client(_Server(_Body([bomb]), 'gzip'), max_response_size=LIMIT))

    assert sizes == [LIMIT + 1]


@pytest.mark.parametrize('encoding', [None, '', 'identity', 'utf-8', 'gzip', 'GZIP', 'identity, gzip', 'gzip, '])
def test_answer_of_the_exact_limit_is_accepted(encoding: t.Optional[str]) -> None:
    data = bytes(range(250)) * 4
    sent = gzip.compress(data) if 'gzip' in (encoding or '').lower() else data
    body = _Body(sent[i : i + 7] for i in range(0, len(sent), 7))

    assert _get(_make_client(_Server(body, encoding), max_response_size=LIMIT)) == data


@pytest.mark.asyncio
async def test_compressed_answer_is_accepted_async() -> None:
    client = await _make_async_client(_Server(_Body([gzip.compress(b'a' * LIMIT)]), 'gzip'), max_response_size=LIMIT)

    assert (await client.request.get(f'{PDS}/xrpc/com.example.get')).body == b'a' * LIMIT


@pytest.mark.parametrize('encoding', ['deflate', 'gzip, gzip', 'br', 'zstd'])
def test_compression_that_can_not_be_limited_is_not_accepted(encoding: str) -> None:
    server = _Server(_Body([gzip.compress(gzip.compress(b'a'))]), encoding)

    with pytest.raises(NetworkError):
        _get(_make_client(server, max_response_size=LIMIT))

    assert server.requests[0].headers.get_list('accept-encoding') == ['gzip']


def test_broken_compression() -> None:
    with pytest.raises(NetworkError):
        _get(_make_client(_Server(_Body([b'not gzip']), 'gzip'), max_response_size=LIMIT))


def test_error_answer_is_limited() -> None:
    with pytest.raises(ResponseTooLargeError):
        _get(_make_client(_Server(_Body([b'a' * (LIMIT + 1)]), status=500), max_response_size=LIMIT))

    with pytest.raises(UnauthorizedError):
        _get(_make_client(_Server(_Body([b'a']), status=401), max_response_size=LIMIT))


@pytest.mark.parametrize('large_path', ['/xrpc/com.example.get', '/next'])
def test_redirect_answers_are_limited(large_path: str) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        body = _Body([b'a' * (LIMIT + 1 if request.url.path == large_path else 1)])
        if request.url.path == '/next':
            return httpx.Response(200, stream=body)

        return httpx.Response(302, headers={'location': '/next'}, stream=body)

    with pytest.raises(ResponseTooLargeError):
        _get(_make_client(answer, max_response_size=LIMIT))


_CAR_TYPE = 'application/vnd.ipld.car'
_JSON_TYPE = 'application/json'

_GET_REPO = models.ComAtprotoSyncGetRepo.Params(did=_FakeSession.did)
_GET_BLOB = models.ComAtprotoSyncGetBlob.Params(did=_FakeSession.did, cid='bafyreib')

_FILE_CALLS: t.Dict[str, t.Callable[[t.Any], t.Any]] = {
    'get_repo': lambda client: client.com.atproto.sync.get_repo(_GET_REPO),
    'get_blob': lambda client: client.com.atproto.sync.get_blob(_GET_BLOB),
    'undeclared query': lambda client: client.invoke_query('com.example.get'),
    'request': lambda client: client.request.get(f'{PDS}/xrpc/com.example.get'),
}
_JSON_CALLS: t.Dict[str, t.Callable[[t.Any], t.Any]] = {
    'query': lambda client: client.com.atproto.server.describe_server(),
    'procedure': lambda client: client.com.atproto.server.create_app_password({'name': 'a'}),
    'procedure without output': lambda client: client.com.atproto.server.revoke_app_password({'name': 'a'}),
    'declared query': lambda client: client.invoke_query('com.example.get', output_encoding=_JSON_TYPE),
}

_file_calls = pytest.mark.parametrize('call', _FILE_CALLS.values(), ids=_FILE_CALLS.keys())
_json_calls = pytest.mark.parametrize('call', _JSON_CALLS.values(), ids=_JSON_CALLS.keys())
_all_calls = pytest.mark.parametrize(
    'call', [*_FILE_CALLS.values(), *_JSON_CALLS.values()], ids=[*_FILE_CALLS.keys(), *_JSON_CALLS.keys()]
)

_DERIVED_CLIENTS: t.Dict[str, t.Callable[[Client], Client]] = {
    'client': lambda client: client,
    'clone': lambda client: client.clone(),
    'with_proxy': lambda client: client.with_proxy('atproto_labeler', 'did:web:a'),
}
_derived_clients = pytest.mark.parametrize('derive', _DERIVED_CLIENTS.values(), ids=_DERIVED_CLIENTS.keys())


def _make_large_server(content_type: str) -> _Server:
    return _Server(_Body([b'a' * 1024 * 1024] * 16 + [b'a']), content_type=content_type)


@_derived_clients
@_file_calls
def test_files_are_not_limited_by_default(
    call: t.Callable[[t.Any], t.Any], derive: t.Callable[[Client], Client]
) -> None:
    server = _make_large_server(_CAR_TYPE)

    call(derive(_make_client(server)))

    assert server.body.read_count == 17
    assert server.requests[0].headers['accept-encoding'] == httpx.Client().headers['accept-encoding']


@_file_calls
@pytest.mark.asyncio
async def test_files_are_not_limited_by_default_async(call: t.Callable[[t.Any], t.Awaitable[t.Any]]) -> None:
    server = _make_large_server(_CAR_TYPE)

    await call(await _make_async_client(server))

    assert server.body.read_count == 17


@pytest.mark.parametrize('content_type', [_JSON_TYPE, _CAR_TYPE])
@_derived_clients
@_json_calls
def test_json_is_limited_by_default(
    call: t.Callable[[t.Any], t.Any], derive: t.Callable[[Client], Client], content_type: str
) -> None:
    client = derive(_make_client(_make_large_server(content_type)))

    with pytest.raises(ResponseTooLargeError) as error:
        call(client)

    assert error.value.max_size == 16 * 1024 * 1024


@pytest.mark.parametrize('content_type', [_JSON_TYPE, _CAR_TYPE])
@_json_calls
@pytest.mark.asyncio
async def test_json_is_limited_by_default_async(
    call: t.Callable[[t.Any], t.Awaitable[t.Any]], content_type: str
) -> None:
    client = await _make_async_client(_make_large_server(content_type))

    with pytest.raises(ResponseTooLargeError):
        await call(client)


def test_json_of_the_exact_default_limit_is_accepted() -> None:
    server = _Server(_Body([b'"', b'a' * (16 * 1024 * 1024 - 2), b'"']), content_type=_JSON_TYPE)

    response = _make_client(server).invoke_query('com.example.get', output_encoding=_JSON_TYPE)

    assert response.content == 'a' * (16 * 1024 * 1024 - 2)


@_all_calls
def test_number_limits_every_response(call: t.Callable[[t.Any], t.Any]) -> None:
    client = _make_client(_Server(_Body([b'a' * (LIMIT + 1)]), content_type=_CAR_TYPE), max_response_size=LIMIT)

    with pytest.raises(ResponseTooLargeError) as error:
        call(client)

    assert error.value.max_size == LIMIT


@_all_calls
@pytest.mark.asyncio
async def test_number_limits_every_response_async(call: t.Callable[[t.Any], t.Awaitable[t.Any]]) -> None:
    server = _Server(_Body([b'a' * (LIMIT + 1)]), content_type=_CAR_TYPE)
    client = await _make_async_client(server, max_response_size=LIMIT)

    with pytest.raises(ResponseTooLargeError):
        await call(client)


@pytest.mark.parametrize('max_response_size', [None, 17 * 1024 * 1024])
@pytest.mark.parametrize('output_encoding', [_JSON_TYPE, _CAR_TYPE])
def test_limit_can_be_removed_or_raised(output_encoding: str, max_response_size: t.Optional[int]) -> None:
    client = _make_client(_make_large_server(_CAR_TYPE), max_response_size=max_response_size)

    body = client.invoke_query('com.example.get', output_encoding=output_encoding).body

    assert body is not None
    assert len(body) == 16 * 1024 * 1024 + 1


@pytest.mark.parametrize('max_response_size', [None, 17 * 1024 * 1024])
@pytest.mark.parametrize('output_encoding', [_JSON_TYPE, _CAR_TYPE])
@pytest.mark.asyncio
async def test_limit_can_be_removed_or_raised_async(output_encoding: str, max_response_size: t.Optional[int]) -> None:
    client = await _make_async_client(_make_large_server(_CAR_TYPE), max_response_size=max_response_size)

    body = (await client.invoke_query('com.example.get', output_encoding=output_encoding)).body

    assert body is not None
    assert len(body) == 16 * 1024 * 1024 + 1


def test_clones_follow_the_limit() -> None:
    client = Client(request=Request(transport=httpx.MockTransport(_Server(_Body([b'a' * (LIMIT + 1)])))))
    early_clone = client.clone()
    client.login_oauth(_FakeSession(), max_response_size=LIMIT)

    for clone in (early_clone, client.clone()):
        with pytest.raises(ResponseTooLargeError):
            _get(clone)


def test_clone_of_the_request_keeps_the_limit() -> None:
    client = _make_client(_Server(_Body([b'a' * (LIMIT + 1)])), max_response_size=LIMIT)

    with pytest.raises(ResponseTooLargeError):
        client.request.clone().get(f'{PDS}/xrpc/com.example.get')


def test_client_without_an_oauth_session_has_no_limit() -> None:
    server = _Server(_Body([gzip.compress(b'a' * (LIMIT + 1))]), 'gzip')
    client = _make_client(server, max_response_size=LIMIT)
    client.logout_oauth()

    assert _get(client) == b'a' * (LIMIT + 1)
    assert server.requests[0].headers['accept-encoding'] == httpx.Client().headers['accept-encoding']


class _OAuthServer:
    """Server whose PDS sends large answers with the chosen status once it is told to."""

    path = '/xrpc/com.example.echo'
    url = f'{OAUTH_PDS}{path}'

    def __init__(self, large_status: int) -> None:
        self.fake = FakeServer()
        self.is_hostile = False
        self._large_status = large_status

    def __call__(self, request: httpx.Request) -> httpx.Response:
        response = self.fake.handle(request)
        if not self.is_hostile or request.url.path != self.path or response.status_code != self._large_status:
            return response

        headers = {'content-encoding': 'gzip'}
        for name in ('dpop-nonce', 'www-authenticate'):
            if name in response.headers:
                headers[name] = response.headers[name]

        return httpx.Response(response.status_code, headers=headers, stream=_Body([gzip.compress(b'a' * (LIMIT + 1))]))

    def expire_tokens(self) -> None:
        self.fake.expire_access_tokens()
        self.is_hostile = True


# the rejected request is the third one, and the one repeated after the refresh is the fourth
_LARGE_ANSWERS = pytest.mark.parametrize(
    ('large_status', 'statuses'), [(401, [401, 200, 401]), (200, [401, 200, 401, 200])]
)


@_LARGE_ANSWERS
def test_limit_holds_around_a_token_refresh(large_status: int, statuses: t.List[int]) -> None:
    server = _OAuthServer(large_status)
    oauth = OAuthClient.loopback(
        scope='atproto', transport=server.fake.transport, id_resolver=fake_id_resolver(server.fake)
    )
    client = Client(request=Request(transport=httpx.MockTransport(server)))
    session = oauth.callback(server.fake.approve(oauth.authorize(HANDLE))).session
    client.login_oauth(session, max_response_size=LIMIT)
    client.request.get(server.url)

    server.expire_tokens()
    with pytest.raises(ResponseTooLargeError):
        client.request.get(server.url)

    assert server.fake.statuses(server.path) == statuses
    assert server.fake.count('/oauth/token') == 2


@_LARGE_ANSWERS
@pytest.mark.asyncio
async def test_limit_holds_around_a_token_refresh_async(large_status: int, statuses: t.List[int]) -> None:
    server = _OAuthServer(large_status)
    oauth = AsyncOAuthClient.loopback(
        scope='atproto', transport=server.fake.transport, id_resolver=async_fake_id_resolver(server.fake)
    )
    client = AsyncClient(request=AsyncRequest(transport=httpx.MockTransport(server)))
    session = (await oauth.callback(server.fake.approve(await oauth.authorize(HANDLE)))).session
    await client.login_oauth(session, max_response_size=LIMIT)
    await client.request.get(server.url)

    server.expire_tokens()
    with pytest.raises(ResponseTooLargeError):
        await client.request.get(server.url)

    assert server.fake.statuses(server.path) == statuses
    assert server.fake.count('/oauth/token') == 2
