"""Login with an account of the AT Protocol, through a fake authorization server."""

import contextlib
import importlib
import typing as t

import httpx
import pytest
import typing_extensions as te
from atproto_oauth import AsyncOAuthClient, AsyncOAuthSession, OAuthClient, OAuthSession
from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcServer
from atproto_server.auth.base import AsyncAuth, Auth
from atproto_server.auth.oauth import AsyncOAuthWebFlow, OAuthWebFlow, SignedCookie

from tests.test_atproto_oauth.fake_server import DID, HANDLE, FakeServer, async_fake_id_resolver, fake_id_resolver
from tests.test_atproto_server.conformance.harness import AnyServer, Feature, Harness, needs

_COOKIE = SignedCookie('a-secret-for-tests-of-32-characters!')
_MOUNT = '/api'
_WAYS = ('http_routes', 'mount_oauth')

_Login = t.Union[OAuthWebFlow, AsyncOAuthWebFlow]


class _DidAuth(Auth[str]):
    """Turns the session into the text that the guarded route of the harness shows."""

    def __init__(self, auth: Auth[OAuthSession]) -> None:
        self._auth = auth

    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return self._auth.authenticate(request, nsid, params).did


class _AsyncDidAuth(AsyncAuth[str]):
    def __init__(self, auth: AsyncAuth[AsyncOAuthSession]) -> None:
        self._auth = auth

    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return (await self._auth.authenticate(request, nsid, params)).did


def _create_login(harness: Harness, authorization_server: FakeServer, mount: str = '') -> _Login:
    redirect_uri = f'http://127.0.0.1{mount}/oauth/callback'
    if harness.is_async:
        async_client = AsyncOAuthClient.loopback(
            redirect_uri,
            transport=authorization_server.transport,
            id_resolver=async_fake_id_resolver(authorization_server),
        )
        return AsyncOAuthWebFlow(async_client, _COOKIE, mount=mount)

    client = OAuthClient.loopback(
        redirect_uri, transport=authorization_server.transport, id_resolver=fake_id_resolver(authorization_server)
    )
    return OAuthWebFlow(client, _COOKIE, mount=mount)


def _create_auth(login: _Login) -> t.Union[Auth[str], AsyncAuth[str]]:
    return _AsyncDidAuth(login.user) if isinstance(login, AsyncOAuthWebFlow) else _DidAuth(login.user)


@contextlib.contextmanager
def _adding_login(way: str, harness: Harness, login: _Login, mount: str = '') -> t.Generator[AnyServer, None, None]:
    """Add the login next to what the harness mounts, through the XRPC server or through the adapter."""
    server = AsyncXrpcServer() if harness.is_async else XrpcServer()
    if way == 'http_routes':
        server.http_routes.update(login.http_routes)
        yield server
        return

    adapter = importlib.import_module(f'atproto_server.ext.{harness.name.partition("-")[0]}')
    if not hasattr(adapter, 'mount_oauth'):
        pytest.skip(f'{adapter.__name__} has no mount_oauth')

    mount_xrpc = adapter.mount_xrpc
    options = {'root_path': mount} if harness.name == 'tornado' else {}

    def mount_both(app: t.Any, *args: t.Any, **kwargs: t.Any) -> None:
        mount_xrpc(app, *args, **kwargs)
        adapter.mount_oauth(app, login, **options)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(adapter, 'mount_xrpc', mount_both)
        yield server


@pytest.fixture
def authorization_server(harness: Harness) -> FakeServer:
    for module in harness.requires:
        pytest.importorskip(module)

    return FakeServer()


@pytest.fixture(params=_WAYS)
def client(
    request: pytest.FixtureRequest, harness: Harness, authorization_server: FakeServer
) -> t.Iterator[httpx.Client]:
    login = _create_login(harness, authorization_server)
    with (
        _adding_login(request.param, harness, login) as server,
        harness.serve_with_route(server, _create_auth(login), []) as url,
        httpx.Client(base_url=url, timeout=None) as client,
    ):
        yield client


def _get_cookie_names(response: httpx.Response) -> t.List[str]:
    return [header.partition('=')[0] for header in response.headers.get_list('set-cookie')]


def _get_location(response: httpx.Response) -> str:
    """Get the path of a redirect. Some frameworks make the address absolute."""
    location = response.url.join(response.headers['location'])
    assert location.netloc == response.url.netloc
    return location.path


@needs(Feature.ROUTE_AUTH)
def test_login_and_logout(client: httpx.Client, authorization_server: FakeServer) -> None:
    assert client.get('/me').status_code == 401

    started = client.post(
        '/oauth/login', data={'identifier': HANDLE}, headers={'origin': str(client.base_url).rstrip('/')}
    )
    assert started.status_code == 303
    assert _get_cookie_names(started) == ['atproto-session-login']

    params = authorization_server.approve(started.headers['location'])
    finished = client.get('/oauth/callback', params=params)
    assert (finished.status_code, _get_location(finished)) == (303, '/')
    assert finished.headers['cache-control'] == 'no-store'
    # a login in another tab still needs the other cookie
    assert _get_cookie_names(finished) == ['atproto-session']
    assert client.get('/oauth/callback', params=params).status_code == 400

    response = client.get('/me')
    assert (response.status_code, response.text) == (200, DID)

    ended = client.post('/oauth/logout')
    assert (ended.status_code, _get_location(ended)) == (303, '/')
    assert client.get('/me').status_code == 401
    assert client.get('/open').text == 'open'


@needs(Feature.ROUTE_AUTH)
def test_refusals(client: httpx.Client, authorization_server: FakeServer) -> None:
    foreign = client.post('/oauth/login', data={'identifier': HANDLE}, headers={'origin': 'https://evil.test'})
    assert foreign.status_code == 403
    assert client.get('/oauth/login').status_code == 405
    assert client.post('/oauth/login', data={'identifier': 'a' * 9000}).status_code == 413
    assert authorization_server.requests == []

    started = client.post('/oauth/login', json={'identifier': HANDLE})
    denied = authorization_server.deny(started.json()['url'])
    page = client.get('/oauth/callback', params={**denied, 'error_description': '<script>'})
    assert page.status_code == 400
    assert page.headers['content-type'] == 'text/html; charset=utf-8'
    assert '&lt;script&gt;' in page.text


@needs(Feature.MOUNT)
@pytest.mark.parametrize('way', _WAYS)
def test_login_under_a_prefix(harness: Harness, authorization_server: FakeServer, way: str) -> None:
    login = _create_login(harness, authorization_server, _MOUNT)
    with (
        _adding_login(way, harness, login, _MOUNT) as server,
        harness.serve(server, _MOUNT) as url,
        httpx.Client(base_url=url, timeout=None) as client,
    ):
        started = client.post(f'{_MOUNT}/oauth/login', data={'identifier': HANDLE, 'next': f'{_MOUNT}/home'})
        params = authorization_server.approve(started.headers['location'])
        finished = client.get(f'{_MOUNT}/oauth/callback', params=params)

        assert (finished.status_code, _get_location(finished)) == (303, f'{_MOUNT}/home')
