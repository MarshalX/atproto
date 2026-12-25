import typing as t

import httpx
import pytest
from atproto_client import AsyncClient, Client, models
from atproto_client.exceptions import BadRequestError, RequestException, UnauthorizedError
from atproto_server import AsyncXrpcServer, Context, XrpcServer
from atproto_server.auth import AsyncServiceAuth, ServiceAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.proxy import AsyncServiceProxy, ProxyRule, ServiceProxy
from atproto_testing import Identities, Identity, run_lifespans, test_client

Params = models.ComAtprotoIdentityResolveHandle.Params
Response = models.ComAtprotoIdentityResolveHandle.Response


def _register(server: t.Any, seen: t.List[t.Any]) -> None:
    def resolve_handle(params: t.Any, ctx: Context[None]) -> t.Dict[str, str]:
        seen.append(ctx.request)
        if params.handle == 'missing.example':
            raise InvalidRequestError('Unable to resolve handle', error='HandleNotFound')

        return {'did': 'invalid' if params.handle == 'broken.example' else 'did:plc:alice'}

    server.add(models.ComAtprotoIdentityResolveHandle, resolve_handle)


def test_sync_client() -> None:
    server = XrpcServer()
    seen: t.List[t.Any] = []
    _register(server, seen)
    client = test_client(server, headers={'X-Test': 'yes'})

    assert isinstance(client, Client)
    assert client.com.atproto.identity.resolve_handle(Params(handle='alice.example')) == Response(did='did:plc:alice')
    assert seen[0].headers['x-test'] == 'yes'

    with pytest.raises(BadRequestError, match='HandleNotFound'):
        client.com.atproto.identity.resolve_handle(Params(handle='missing.example'))
    with pytest.raises(RequestException):
        client.com.atproto.identity.resolve_handle(Params(handle='broken.example'))

    assert server.validate_output == 'log'


@pytest.mark.asyncio
async def test_async_client() -> None:
    server = AsyncXrpcServer()
    seen: t.List[t.Any] = []
    _register(server, seen)
    client = test_client(server, headers={'X-Test': 'yes'})

    assert isinstance(client, AsyncClient)
    response = await client.com.atproto.identity.resolve_handle(Params(handle='alice.example'))
    assert response == Response(did='did:plc:alice')
    assert seen[0].headers['x-test'] == 'yes'

    with pytest.raises(BadRequestError, match='HandleNotFound'):
        await client.com.atproto.identity.resolve_handle(Params(handle='missing.example'))
    with pytest.raises(RequestException):
        await client.com.atproto.identity.resolve_handle(Params(handle='broken.example'))


def test_clients_share_the_lifespans_of_a_sync_server() -> None:
    server = XrpcServer()
    events: t.List[str] = []
    _register(server, [])

    @server.lifespan
    def lifespan() -> t.Iterator[None]:
        events.append('start')
        yield
        events.append('stop')

    test_client(server).com.atproto.identity.resolve_handle(Params(handle='alice.example'))
    assert events == []

    with run_lifespans(server):
        for _ in range(3):
            test_client(server).com.atproto.identity.resolve_handle(Params(handle='alice.example'))
        assert events == ['start']

    assert events == ['start', 'stop']


@pytest.mark.asyncio
async def test_clients_share_the_lifespans_of_an_async_server() -> None:
    server = AsyncXrpcServer()
    events: t.List[str] = []
    _register(server, [])

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        events.append('start')
        yield
        events.append('stop')

    async with run_lifespans(server):
        for _ in range(3):
            await test_client(server).com.atproto.identity.resolve_handle(Params(handle='alice.example'))

    assert events == ['start', 'stop']


@pytest.mark.asyncio
async def test_async_client_does_not_start_lifespans() -> None:
    server = AsyncXrpcServer()
    events: t.List[str] = []
    _register(server, [])

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        events.append('start')
        yield

    await test_client(server).com.atproto.identity.resolve_handle(Params(handle='alice.example'))
    assert events == []


@pytest.mark.asyncio
@pytest.mark.parametrize('is_async', [False, True])
async def test_account_calls_proxied_methods(is_async: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: t.List[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        body = httpx.ByteStream(b'{"did":"did:plc:bob"}')
        return httpx.Response(200, headers={'content-type': 'application/json'}, stream=body)

    options: t.Dict[str, t.Any] = {
        'allow': [ProxyRule('did:web:a.example#appview', ['com.atproto.*'], url='https://a.example')],
        'signer': lambda _: None,
    }
    audience = 'did:web:pds.example'
    server: t.Union[XrpcServer, AsyncXrpcServer]
    proxy: t.Any
    if is_async:
        proxy = AsyncServiceProxy(auth=AsyncServiceAuth(audience), **options)
        server = AsyncXrpcServer(proxy=proxy)
    else:
        proxy = ServiceProxy(auth=ServiceAuth(audience), **options)
        server = XrpcServer(proxy=proxy)

    monkeypatch.setattr(proxy, '_private_transport', httpx.MockTransport(respond))
    auth = proxy.auth
    alice = Identities().create('alice.test')
    headers = {'atproto-proxy': 'did:web:a.example#appview'}

    async def resolve(as_: t.Optional[Identity]) -> t.Any:
        client = test_client(server, as_=as_, headers=headers)
        result: t.Any = client.com.atproto.identity.resolve_handle({'handle': 'bob.test'})
        return await result if is_async else result

    assert (await resolve(alice)).did == 'did:plc:bob'
    with pytest.raises(UnauthorizedError):
        await resolve(None)

    assert calls == ['/xrpc/com.atproto.identity.resolveHandle']
    assert proxy.auth is auth
