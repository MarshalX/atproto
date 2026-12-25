import asyncio
import inspect
import json
import time
import typing as t
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx
import pytest
from atproto_crypto.jwk import base64url_decode, base64url_encode, generate_p256_jwk
from atproto_oauth import AsyncOAuthClient, MemoryStore, OAuthClient
from atproto_oauth.stores import SQLiteStorage
from atproto_server import XrpcRequest, XrpcResponse
from atproto_server.auth.oauth import AsyncOAuthWebFlow, LoginFailure, OAuthWebFlow, SignedCookie, is_local_path
from atproto_server.exceptions import ForbiddenError, MissingCredentialsError, UpstreamError
from cryptography.fernet import Fernet

from tests.test_atproto_oauth.fake_server import (
    BOB_DID,
    DID,
    HANDLE,
    Account,
    FakeServer,
    async_fake_id_resolver,
    fake_id_resolver,
)

_ORIGIN = 'https://app.test'
_SECRET = 'a-secret-for-tests-of-32-characters!'  # noqa: S105
_OTHER_SECRET = 'another-secret-of-more-than-32-chars'  # noqa: S105
_SESSION = '__Host-atproto-session'
_ATTEMPT = '__Host-atproto-session-login'
_FORM = 'application/x-www-form-urlencoded'

_Login = t.Union[OAuthWebFlow, AsyncOAuthWebFlow]
_CreateLogin = t.Callable[..., _Login]


def _run(result: t.Any) -> t.Any:
    async def wait() -> t.Any:
        return await result

    return asyncio.run(wait()) if inspect.isawaitable(result) else result


class _Browser:
    """Keeps cookies between requests, without any framework in between."""

    def __init__(self, login: _Login, host: str = 'app.test') -> None:
        self.login = login
        self.host = host
        self.cookies: t.Dict[str, str] = {}

    def _build_request(self, method: str, query: str, body: bytes, headers: t.Mapping[str, str]) -> XrpcRequest:
        chunks = [body]

        def read_chunk() -> bytes:
            return chunks.pop() if chunks else b''

        async def read_chunk_async() -> bytes:
            return read_chunk()

        cookies = '; '.join(f'{name}={value}' for name, value in self.cookies.items())
        return XrpcRequest(
            method=method,
            nsid='',
            headers={'host': self.host, **({'cookie': cookies} if cookies else {}), **headers},
            read_chunk=read_chunk_async if isinstance(self.login, AsyncOAuthWebFlow) else read_chunk,
            query=query,
        )

    def send(
        self,
        method: str,
        path: str,
        query: str = '',
        *,
        body: bytes = b'',
        headers: t.Optional[t.Mapping[str, str]] = None,
    ) -> XrpcResponse:
        request = self._build_request(method, query, body, headers or {})
        response: XrpcResponse = _run(self.login.handle_http_route(path, request))
        for header in response.headers.get_all('set-cookie'):
            ((name, morsel),) = SimpleCookie(header).items()
            if morsel['max-age'] == '0':
                self.cookies.pop(name, None)
            else:
                self.cookies[name] = morsel.value

        return response

    def start(self, headers: t.Optional[t.Mapping[str, str]] = None, **fields: t.Any) -> XrpcResponse:
        body = urlencode({'identifier': HANDLE, **fields}).encode()
        return self.send('POST', '/oauth/login', body=body, headers={'content-type': _FORM, **(headers or {})})

    def finish(self, server: FakeServer, started: XrpcResponse, did: str = DID) -> XrpcResponse:
        assert started.status == 303
        return self.send('GET', '/oauth/callback', urlencode(server.approve(started.headers['location'], did)))

    def log_in(self, server: FakeServer, did: str = DID, **fields: t.Any) -> XrpcResponse:
        return self.finish(server, self.start(**fields), did)

    def get_user(self, method: str = 'GET', headers: t.Optional[t.Mapping[str, str]] = None) -> str:
        session = _run(self.login.user.authenticate(self._build_request(method, '', b'', headers or {}), ''))
        return t.cast('str', session.did)

    def is_logged_in(self) -> bool:
        try:
            self.get_user()
        except MissingCredentialsError:
            return False

        return True


@pytest.fixture(scope='module')
def key() -> t.Dict[str, t.Any]:
    return generate_p256_jwk('key-1')


@pytest.fixture
def server(key: t.Dict[str, t.Any]) -> FakeServer:
    public_key = {name: value for name, value in key.items() if name != 'd'}
    return FakeServer(
        client_jwks={'keys': [public_key]}, accounts={DID: Account(), BOB_DID: Account(BOB_DID, 'bob.test')}
    )


@pytest.fixture(params=['sync', 'async'])
def create_login(request: pytest.FixtureRequest, server: FakeServer, key: t.Dict[str, t.Any]) -> _CreateLogin:
    """Create logins of one application, like the processes that serve it."""
    stores: t.Dict[str, t.Any] = {'state_store': MemoryStore(), 'session_store': MemoryStore()}
    metadata = {'jwks_uri': f'{_ORIGIN}/oauth/jwks.json'}
    client_id = f'{_ORIGIN}/oauth/client-metadata.json'

    def create(
        secret: t.Union[str, t.List[str]] = _SECRET,
        max_age: int = 3600,
        redirect_uri: str = f'{_ORIGIN}/oauth/callback',
        **kwargs: t.Any,
    ) -> _Login:
        cookie = SignedCookie(secret, max_age=max_age)
        is_loopback = redirect_uri.startswith('http://')
        if request.param == 'sync':
            options: t.Dict[str, t.Any] = dict(stores, transport=server.transport, id_resolver=fake_id_resolver(server))
            client = (
                OAuthClient.loopback(redirect_uri, **options)
                if is_loopback
                else OAuthClient.confidential(client_id, redirect_uri, 'atproto', [key], metadata, **options)
            )
            return OAuthWebFlow(client, cookie, **kwargs)

        async_options: t.Dict[str, t.Any] = dict(
            stores, transport=server.transport, id_resolver=async_fake_id_resolver(server)
        )
        async_client = (
            AsyncOAuthClient.loopback(redirect_uri, **async_options)
            if is_loopback
            else AsyncOAuthClient.confidential(client_id, redirect_uri, 'atproto', [key], metadata, **async_options)
        )
        return AsyncOAuthWebFlow(async_client, cookie, **kwargs)

    return create


@pytest.fixture
def browser(create_login: _CreateLogin) -> _Browser:
    return _Browser(create_login())


def _get_text(response: XrpcResponse) -> str:
    assert isinstance(response.body, bytes)
    return response.body.decode('UTF-8')


def test_login_and_logout(browser: _Browser, server: FakeServer) -> None:
    assert not browser.is_logged_in()

    started = browser.start()
    assert (started.status, urlsplit(started.headers['location']).netloc) == (303, 'auth.test')
    finished = browser.finish(server, started)
    assert (finished.status, finished.headers['location']) == (303, '/')
    assert browser.get_user() == DID

    ended = browser.send('POST', '/oauth/logout')
    assert (ended.status, ended.headers['location']) == (303, '/')
    assert browser.cookies == {}
    assert not browser.is_logged_in()
    assert server.grants[0].revoked


def test_documents_of_the_client(browser: _Browser) -> None:
    metadata = json.loads(_get_text(browser.send('GET', '/oauth/client-metadata.json')))
    assert metadata['redirect_uris'] == [f'{_ORIGIN}/oauth/callback']

    keys = json.loads(_get_text(browser.send('GET', '/oauth/jwks.json')))['keys']
    assert [(key['kid'], 'd' in key) for key in keys] == [('key-1', False)]
    assert browser.send('HEAD', '/oauth/jwks.json').body == b''
    assert browser.send('POST', '/oauth/jwks.json').status == 405


def test_cookies_are_protected(browser: _Browser, server: FakeServer) -> None:
    started = browser.start()
    finished = browser.finish(server, started)

    cookies = [*started.headers.get_all('set-cookie'), *finished.headers.get_all('set-cookie')]
    assert [cookie.partition('=')[0] for cookie in cookies] == [_ATTEMPT, _SESSION]
    for cookie in cookies:
        assert {'Path=/', 'HttpOnly', 'SameSite=Lax', 'Secure'} <= set(cookie.split('; '))
        assert 'Domain' not in cookie

    for response in (started, finished, browser.send('POST', '/oauth/logout')):
        assert response.headers['cache-control'] == 'no-store'


@pytest.mark.parametrize('cookie', [None, 'foreign', 'changed'])
def test_callback_needs_the_browser_that_started(
    browser: _Browser, server: FakeServer, create_login: _CreateLogin, cookie: t.Optional[str]
) -> None:
    params = urlencode(server.approve(browser.start().headers['location']))
    victim = _Browser(create_login())
    if cookie == 'foreign':
        victim.start()
    elif cookie == 'changed':
        victim.cookies[_ATTEMPT] = browser.cookies[_ATTEMPT][:-2] + 'AA'

    assert victim.send('GET', '/oauth/callback', params).status == 400
    assert _SESSION not in victim.cookies
    assert server.count('/oauth/token') == 0

    # the attempt is not lost for the browser it belongs to
    assert browser.send('GET', '/oauth/callback', params).status == 303


def test_callback_can_not_be_replayed(browser: _Browser, server: FakeServer) -> None:
    params = urlencode(server.approve(browser.start().headers['location']))
    attempt = dict(browser.cookies)
    assert browser.send('GET', '/oauth/callback', params).status == 303
    requests = len(server.requests)

    browser.cookies = attempt
    assert browser.send('GET', '/oauth/callback', params).status == 400
    assert browser.cookies == attempt
    assert len(server.requests) == requests


def test_attempt_expires(browser: _Browser, server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
    params = urlencode(server.approve(browser.start().headers['location']))
    now = time.time()
    monkeypatch.setattr('atproto_server.auth._cookies.time.time', lambda: now + 31 * 60)

    assert browser.send('GET', '/oauth/callback', params).status == 400


def test_session_cookie_is_not_an_attempt(browser: _Browser, server: FakeServer) -> None:
    browser.log_in(server)
    params = urlencode(server.approve(browser.start().headers['location']))
    browser.cookies[_ATTEMPT] = browser.cookies[_SESSION]

    assert browser.send('GET', '/oauth/callback', params).status == 400


def test_cookie_is_only_accepted_under_its_name() -> None:
    cookie = SignedCookie(_SECRET)
    value = cookie.encode(_ATTEMPT, {'id': 'a'}, 60)

    assert cookie.decode(_ATTEMPT, value) is not None
    assert cookie.decode(_SESSION, value) is None


def test_logins_in_two_tabs(browser: _Browser, server: FakeServer) -> None:
    first, second = browser.start(next='/first'), browser.start(next='/second')

    assert second.status == 303
    assert browser.finish(server, first).headers['location'] == '/first'
    assert browser.finish(server, second).headers['location'] == '/second'
    assert browser.is_logged_in()


@pytest.mark.parametrize(
    ('path', 'is_local'),
    [
        ('/', True),
        ('/home?tab=1#top', True),
        ('/caf%C3%A9/a%20b', True),
        ('/search?q=https://example.com//', True),
        ('', False),
        ('home', False),
        ('https://evil.test', False),
        ('//evil.test', False),
        ('/\\evil.test', False),
        ('/a\\b', False),
        ('\\\\evil.test', False),
        ('/%2Fevil.test', False),
        ('/%5Cevil.test', False),
        ('/%252Fevil.test', False),
        ('/a%252520b', True),
        ('/%' + '25' * 1000, False),
        ('%2F%2Fevil.test', False),
        ('/%09/evil.test', False),
        ('/%0D%0Aset-cookie:a', False),
        ('/\t/evil.test', False),
        ('/\n/evil.test', False),
        (' /home', False),
        ('/caf\u00e9', False),
        ('javascript:alert(1)', False),
        ('/' + 'a' * 2048, False),
    ],
)
def test_local_paths(path: str, is_local: bool, create_login: _CreateLogin, server: FakeServer) -> None:
    assert is_local_path(path) is is_local
    if is_local:
        assert _Browser(create_login(after_login=path)).log_in(server).headers['location'] == path
        assert _Browser(create_login()).log_in(server, next=path).headers['location'] == path
        return

    for option in ('after_login', 'after_logout'):
        with pytest.raises(ValueError, match='must be a path of this application'):
            create_login(**{option: path})

    # an empty field of a form means that there is none
    if path:
        assert _Browser(create_login()).start(next=path).status == 400


@pytest.mark.parametrize('path', ['/oauth/login', '/oauth/logout'])
@pytest.mark.parametrize(
    ('headers', 'is_allowed'),
    [
        ({}, True),
        ({'origin': _ORIGIN}, True),
        ({'sec-fetch-site': 'none'}, True),
        ({'origin': _ORIGIN, 'sec-fetch-site': 'same-origin'}, True),
        ({'origin': 'https://trusted.test', 'sec-fetch-site': 'cross-site'}, True),
        ({'origin': 'https://evil.test'}, False),
        ({'origin': 'http://app.test'}, False),
        ({'origin': 'null'}, False),
        ({'sec-fetch-site': 'cross-site'}, False),
        ({'sec-fetch-site': 'same-site'}, False),
        ({'origin': _ORIGIN, 'sec-fetch-site': 'cross-site'}, False),
    ],
)
def test_other_sites_can_not_log_in_or_out(
    create_login: _CreateLogin, server: FakeServer, path: str, headers: t.Dict[str, str], is_allowed: bool
) -> None:
    browser = _Browser(create_login(trusted_origins=['https://trusted.test']))
    browser.log_in(server)
    requests = len(server.requests)

    response = browser.start(headers) if path.endswith('login') else browser.send('POST', path, headers=headers)
    assert response.status == (303 if is_allowed else 403)
    if not is_allowed:
        assert browser.is_logged_in()
        assert len(server.requests) == requests


@pytest.mark.parametrize('path', ['/oauth/login', '/oauth/logout'])
def test_links_can_not_log_in_or_out(browser: _Browser, server: FakeServer, path: str) -> None:
    browser.log_in(server)

    response = browser.send('GET', path, f'identifier={HANDLE}')
    assert (response.status, response.headers['allow']) == (405, 'POST')
    assert browser.is_logged_in()


def test_user_is_not_taken_from_requests_of_other_sites(browser: _Browser, server: FakeServer) -> None:
    browser.log_in(server)
    foreign = {'sec-fetch-site': 'cross-site'}

    assert browser.get_user('GET', foreign) == DID
    assert browser.get_user('POST', {'sec-fetch-site': 'same-origin'}) == DID
    with pytest.raises(ForbiddenError):
        browser.get_user('POST', foreign)


def test_other_sites_can_not_subscribe_as_the_user(browser: _Browser, server: FakeServer) -> None:
    browser.log_in(server)
    handshake = {'upgrade': 'websocket', 'sec-websocket-version': '13'}

    assert browser.get_user('GET', {**handshake, 'origin': _ORIGIN}) == DID
    with pytest.raises(ForbiddenError):
        browser.get_user('GET', {**handshake, 'origin': 'https://evil.test'})


def test_logout_during_an_outage(browser: _Browser, server: FakeServer) -> None:
    browser.log_in(server)
    server.forced_responses['/oauth/revoke'] = httpx.Response(503)

    assert browser.send('POST', '/oauth/logout').status == 303
    assert browser.cookies == {}
    assert not browser.is_logged_in()


def test_stolen_cookie_is_useless_after_logout(
    browser: _Browser, server: FakeServer, create_login: _CreateLogin
) -> None:
    browser.log_in(server)
    thief = _Browser(create_login())
    thief.cookies = dict(browser.cookies)
    assert thief.is_logged_in()

    browser.send('POST', '/oauth/logout')
    assert not thief.is_logged_in()

    # neither a new login brings it back, nor can it end that login
    browser.log_in(server)
    assert not thief.is_logged_in()
    thief.send('POST', '/oauth/logout')
    assert browser.is_logged_in()


def test_browsers_of_one_account_share_the_session(
    browser: _Browser, server: FakeServer, create_login: _CreateLogin
) -> None:
    phone = _Browser(create_login())
    browser.log_in(server)
    phone.log_in(server)
    assert browser.is_logged_in()
    assert phone.is_logged_in()

    phone.send('POST', '/oauth/logout')
    assert not browser.is_logged_in()


def test_login_replaces_a_planted_session(browser: _Browser, server: FakeServer, create_login: _CreateLogin) -> None:
    attacker = _Browser(create_login())
    attacker.log_in(server, BOB_DID, identifier='bob.test')
    browser.cookies = dict(attacker.cookies)

    browser.log_in(server)
    assert browser.get_user() == DID
    assert attacker.get_user() == BOB_DID


def test_session_that_the_server_ended_is_no_login(browser: _Browser, server: FakeServer) -> None:
    server.expires_in = 1
    browser.log_in(server)
    server.grants[0].revoked = True

    assert not browser.is_logged_in()


def test_outage_does_not_log_out(browser: _Browser, server: FakeServer) -> None:
    server.expires_in = 1
    browser.log_in(server)
    server.forced_responses['/oauth/token'] = httpx.Response(503)
    with pytest.raises(UpstreamError):
        browser.get_user()

    del server.forced_responses['/oauth/token']
    assert browser.is_logged_in()


def test_secret_can_be_replaced(browser: _Browser, server: FakeServer, create_login: _CreateLogin) -> None:
    browser.log_in(server)

    browser.login = create_login(secret=[_OTHER_SECRET, _SECRET])
    assert browser.is_logged_in()
    browser.log_in(server)

    browser.login = create_login(secret=_OTHER_SECRET)
    assert browser.is_logged_in()
    browser.login = create_login(secret=_SECRET)
    assert not browser.is_logged_in()


def test_session_cookie_expires(browser: _Browser, server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    monkeypatch.setattr('atproto_server.auth._cookies.time.time', lambda: now)
    browser.log_in(server)
    monkeypatch.setattr('atproto_server.auth._cookies.time.time', lambda: now + 3599)
    assert browser.is_logged_in()

    monkeypatch.setattr('atproto_server.auth._cookies.time.time', lambda: now + 3601)
    assert not browser.is_logged_in()


def test_changed_cookie_is_ignored(browser: _Browser, server: FakeServer) -> None:
    browser.log_in(server)
    payload, _, signature = browser.cookies[_SESSION].partition('.')
    content = {**json.loads(base64url_decode(payload)), 'did': BOB_DID}
    forged = base64url_encode(json.dumps(content).encode())

    for value in (f'{forged}.{signature}', payload, f'{payload}.', f'.{signature}', '', '\u00e9.\u00e9', 'a' * 5000):
        browser.cookies[_SESSION] = value
        assert not browser.is_logged_in()


@pytest.mark.parametrize('secret', ['short', [], [_SECRET, 'short']])
def test_weak_secret_is_refused(secret: t.Union[str, t.List[str]]) -> None:
    with pytest.raises(ValueError, match='at least 32 characters'):
        SignedCookie(secret)


def test_errors_of_the_authorization_server_are_escaped(browser: _Browser, server: FakeServer) -> None:
    params = server.deny(browser.start().headers['location'])
    attack = '<script>alert(1)</script>"\''
    response = browser.send('GET', '/oauth/callback', urlencode({**params, 'error_description': attack}))

    page = _get_text(response)
    assert response.status == 400
    assert response.headers['content-type'] == 'text/html; charset=utf-8'
    assert "default-src 'none'" in response.headers['content-security-policy']
    assert 'The login was not approved.' in page
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in page
    assert '<script' not in page


def test_long_error_description_is_cut(browser: _Browser, server: FakeServer) -> None:
    params = server.deny(browser.start().headers['location'])
    page = _get_text(browser.send('GET', '/oauth/callback', urlencode({**params, 'error_description': 'z' * 1000})))

    assert page.count('z') == 200


def test_unreadable_session_asks_to_log_in(server: FakeServer, tmp_path: Path) -> None:
    def create(cipher: t.Optional[Fernet]) -> t.Tuple[SQLiteStorage, OAuthWebFlow]:
        storage = SQLiteStorage(tmp_path / 'oauth.sqlite3', cipher=cipher)
        client = OAuthClient.loopback(
            'http://127.0.0.1/oauth/callback',
            state_store=storage.states,
            session_store=storage.sessions,
            lock=storage.lock,
            transport=server.transport,
            id_resolver=fake_id_resolver(server),
        )
        return storage, OAuthWebFlow(client, SignedCookie(_SECRET))

    server.client_jwks = None
    plain, login = create(None)
    browser = _Browser(login, '127.0.0.1')
    browser.log_in(server)
    assert browser.is_logged_in()

    encrypted, browser.login = create(Fernet(Fernet.generate_key()))
    cookies = dict(browser.cookies)
    assert not browser.is_logged_in()
    assert browser.send('POST', '/oauth/logout').status == 303
    assert browser.cookies == {}

    browser.cookies = cookies
    assert browser.log_in(server).status == 303
    assert browser.is_logged_in()
    plain.close()
    encrypted.close()


def test_unknown_callback_reflects_nothing(browser: _Browser) -> None:
    query = urlencode({'state': 'x', 'error': 'call-555', 'error_description': 'call-555'})

    response = browser.send('GET', '/oauth/callback', query)
    assert response.status == 400
    assert 'call-555' not in _get_text(response)


def test_error_page_can_be_replaced(create_login: _CreateLogin, server: FakeServer) -> None:
    failures: t.List[LoginFailure] = []

    def render(failure: LoginFailure) -> str:
        failures.append(failure)
        return 'own page'

    browser = _Browser(create_login(render_error=render))
    params = server.deny(browser.start().headers['location'])

    assert _get_text(browser.send('GET', '/oauth/callback', urlencode(params))) == 'own page'
    assert failures == [
        LoginFailure(400, 'The login was not approved.', 'access_denied', 'The user denied the request')
    ]


def test_login_with_json(browser: _Browser, server: FakeServer) -> None:
    headers = {'content-type': 'application/json; charset=utf-8'}
    body = json.dumps({'identifier': f' @{HANDLE} ', 'next': '/home'}).encode()
    response = browser.send('POST', '/oauth/login', body=body, headers=headers)

    assert response.status == 200
    params = server.approve(json.loads(_get_text(response))['url'])
    assert browser.send('GET', '/oauth/callback', urlencode(params)).headers['location'] == '/home'

    refused = browser.send('POST', '/oauth/login', body=b'{}', headers=headers)
    assert (refused.status, json.loads(_get_text(refused))['error']) == (400, 'InvalidRequest')


@pytest.mark.parametrize(
    ('content_type', 'body', 'status'),
    [
        (_FORM, b'', 400),
        (_FORM, b'identifier=+', 400),
        (_FORM, b'identifier=%FF', 400),
        (_FORM, b'\xff', 400),
        (_FORM, b'&'.join([b'a=b'] * 100), 400),
        (_FORM, b'identifier=' + b'a' * 8192, 413),
        ('application/json', b'[]', 400),
        ('application/json', b'{', 400),
        ('application/json', b'{"identifier": 1}', 400),
        ('application/json', b'{"identifier": "alice.test", "next": 1}', 400),
        ('application/json', b'[' * 8000, 400),
        ('text/plain', b'identifier=alice.test', 415),
        ('', b'identifier=alice.test', 415),
    ],
)
def test_malformed_form(browser: _Browser, server: FakeServer, content_type: str, body: bytes, status: int) -> None:
    response = browser.send('POST', '/oauth/login', body=body, headers={'content-type': content_type})

    assert response.status == status
    assert server.requests == []


def test_unknown_handle_gives_no_details(browser: _Browser) -> None:
    response = browser.start(identifier='nobody.test')

    assert response.status == 400
    assert 'Check the handle' in _get_text(response)
    assert 'nobody' not in _get_text(response)


def test_outage_of_the_authorization_server(browser: _Browser, server: FakeServer) -> None:
    server.forced_responses['/oauth/par'] = httpx.Response(500, text='secret detail')

    response = browser.start()
    assert response.status == 502
    assert 'secret detail' not in _get_text(response)
    assert _ATTEMPT not in browser.cookies


def test_loopback_development(create_login: _CreateLogin, server: FakeServer) -> None:
    server.client_jwks = None
    login = create_login(redirect_uri='http://127.0.0.1/oauth/callback')
    assert sorted(login.http_routes) == ['/oauth/callback', '/oauth/login', '/oauth/logout']

    browser = _Browser(login, '127.0.0.1:8000')
    started = browser.start({'origin': 'http://127.0.0.1:8000'})
    assert 'Secure' not in started.headers['set-cookie']
    (request,) = server.par_requests.values()
    assert request['redirect_uri'] == 'http://127.0.0.1:8000/oauth/callback'

    browser.finish(server, started)
    assert sorted(browser.cookies) == ['atproto-session', 'atproto-session-login']
    assert browser.get_user() == DID
    assert browser.start({'origin': 'http://127.0.0.1:9000'}).status == 403


@pytest.mark.parametrize('host', ['localhost:8000', 'evil.test', '127.0.0.1:port', ''])
def test_loopback_development_at_another_name(create_login: _CreateLogin, server: FakeServer, host: str) -> None:
    browser = _Browser(create_login(redirect_uri='http://127.0.0.1/oauth/callback'), host)

    assert browser.start().status == 400
    assert server.requests == []


def test_mounted_application(create_login: _CreateLogin) -> None:
    login = create_login(mount='/oauth/', login_path='/login', logout_path='/logout')
    assert sorted(login.http_routes) == ['/callback', '/client-metadata.json', '/jwks.json', '/login', '/logout']

    with pytest.raises(ValueError, match='outside of the mount point'):
        create_login(mount='/app')
    with pytest.raises(ValueError, match='used twice'):
        create_login(login_path='/oauth/callback')


def test_optional_user(browser: _Browser, server: FakeServer) -> None:
    def get_did() -> t.Optional[str]:
        request = browser._build_request('GET', '', b'', {})
        session = _run(browser.login.user.optional().authenticate(request, ''))
        return None if session is None else t.cast('str', session.did)

    assert get_did() is None
    browser.log_in(server)
    assert get_did() == DID

    browser.cookies[_SESSION] = 'old'
    assert get_did() is None


@pytest.mark.parametrize('origin', ['https://app.test:443', 'https://App.test'])
def test_redirect_uri_with_another_spelling_of_the_origin(create_login: _CreateLogin, origin: str) -> None:
    login = create_login(redirect_uri=f'{origin}/oauth/callback')
    assert {'/oauth/client-metadata.json', '/oauth/jwks.json'} <= set(login.http_routes)

    response = _Browser(login).send('POST', '/oauth/logout', headers={'origin': _ORIGIN})
    assert response.status == 303
