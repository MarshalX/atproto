"""Accounts and servers of a private network."""

import asyncio
import typing as t

import pytest
from atproto_oauth import AsyncOAuthClient, OAuthClient
from atproto_oauth.exceptions import OAuthResolverError, UnsafeUrlError
from atproto_oauth.resolver import ensure_safe_identifier

from tests.test_atproto_oauth import fake_server, test_async_client, test_client
from tests.test_atproto_oauth.fake_server import DID, Account, FakeServer

_HANDLE = 'alice.internal'
_PDS = 'https://10.0.0.5'
_Login = t.Callable[..., str]


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeServer:
    monkeypatch.setattr(fake_server, 'PDS', _PDS)
    monkeypatch.setattr(fake_server, 'ISSUER', 'https://auth.internal')
    return FakeServer(accounts={DID: Account(handle=_HANDLE, pds=_PDS)})


@pytest.fixture(params=['sync', 'async'])
def log_in(request: pytest.FixtureRequest, server: FakeServer) -> _Login:
    def log_in(identifier: str, **options: t.Any) -> str:
        if request.param == 'sync':
            result = test_client.login(test_client.make_client(server, **options), server, identifier)
        else:
            client = test_async_client.make_client(server, **options)
            result = asyncio.run(test_async_client.login(client, server, identifier))

        return t.cast('str', result.session.did)

    return log_in


@pytest.mark.parametrize('identifier', [_HANDLE, DID, _PDS])
def test_login_in_a_private_network(log_in: _Login, server: FakeServer, identifier: str) -> None:
    with pytest.raises((UnsafeUrlError, OAuthResolverError)):
        log_in(identifier)

    assert server.requests == []
    assert log_in(identifier, allow_private_network=True) == DID


def test_authorization_server_in_a_private_network(
    log_in: _Login, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fake_server, 'PDS', 'https://pds.test')
    server.accounts[DID] = Account(pds='https://pds.test')
    with pytest.raises((UnsafeUrlError, OAuthResolverError)):
        log_in('https://pds.test')

    assert log_in('https://pds.test', allow_private_network=True) == DID


@pytest.mark.parametrize('identifier', ['did:web:10.0.0.5', 'did:web:intranet', 'did:web:pds.internal', _HANDLE])
def test_identifiers_of_a_private_network(identifier: str) -> None:
    ensure_safe_identifier(identifier, allow_http=False, allow_private_network=True)

    with pytest.raises((UnsafeUrlError, OAuthResolverError)):
        ensure_safe_identifier(identifier, allow_http=False)


@pytest.mark.parametrize('identifier', ['did:web:pds.internal%3A8443', 'did:web:pds.internal:path', 'a.internal/path'])
def test_identifiers_still_can_not_choose_the_url(identifier: str) -> None:
    with pytest.raises(OAuthResolverError):
        ensure_safe_identifier(identifier, allow_http=False, allow_private_network=True)


@pytest.mark.parametrize('is_allowed', [False, True])
@pytest.mark.parametrize(
    ('client_type', 'resolver_name'), [(OAuthClient, 'IdResolver'), (AsyncOAuthClient, 'AsyncIdResolver')]
)
def test_option_reaches_the_connections_and_the_default_resolver(
    client_type: t.Type[t.Union[OAuthClient, AsyncOAuthClient]],
    resolver_name: str,
    is_allowed: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    options: t.Dict[str, object] = {}

    def create_resolver(**kwargs: object) -> None:
        options.update(kwargs)

    monkeypatch.setattr(f'atproto_identity.resolver.{resolver_name}', create_resolver)

    client = client_type.loopback(allow_private_network=is_allowed)
    assert client._http._is_allowed_address('10.0.0.5') is is_allowed
    assert options == {'allow_localhost': False, 'allow_private_network': is_allowed}
