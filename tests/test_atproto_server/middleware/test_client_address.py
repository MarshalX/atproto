import typing as t

import pytest
from atproto_server import Headers, TrustedProxies
from atproto_server.middleware import RateLimit, Window

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, returning
from tests.test_atproto_server.middleware.helpers import create_request, create_server, send, serve

PROXY: t.Final = '10.0.0.1'
CLIENT: t.Final = '198.51.100.7'


def _find(value: t.Union[str, t.List[str]], peer: t.Optional[str] = PROXY, header: t.Any = 'x-forwarded-for') -> object:
    values = [value] if isinstance(value, str) else value
    proxies = TrustedProxies(['10.0.0.0/8', '2001:db8:ffff::/48', 'unix'], header=header)
    return proxies.find_client(peer, Headers([(header, item) for item in values]))


@pytest.mark.parametrize(
    ('value', 'client'),
    [
        (CLIENT, CLIENT),
        (f'1.2.3.4, {CLIENT}', CLIENT),
        (f'10.9.9.9, {CLIENT}', CLIENT),
        (f'1.2.3.4, {CLIENT}, 10.0.0.2', CLIENT),
        (['1.2.3.4', CLIENT], CLIENT),
        (f'{CLIENT}:5123', CLIENT),
        ('[2001:db8::7]:5123', '2001:db8::7'),
        (f'::ffff:{CLIENT}', CLIENT),
        (f'{CLIENT}, ::ffff:10.0.0.2', CLIENT),
        (f'{CLIENT}, 2001:db8:ffff::5', CLIENT),
        ('10.0.0.3, 10.0.0.2', '10.0.0.3'),
        # nothing to the left of an unreadable entry can be trusted
        ('1.2.3.4, unknown', PROXY),
        ('1.2.3.4, unknown, 10.0.0.2', '10.0.0.2'),
        ('', PROXY),
        ('1.2.3.4,', PROXY),
    ],
)
def test_header_is_read_from_the_right(value: t.Union[str, t.List[str]], client: str) -> None:
    assert _find(value) == client


@pytest.mark.parametrize('peer', ['203.0.113.9', '2001:db8::1', 'testclient'])
def test_header_of_a_stranger_is_ignored(peer: str) -> None:
    assert _find('1.2.3.4', peer) == peer


def test_unix_socket() -> None:
    assert _find(CLIENT, None) == CLIENT
    assert _find(CLIENT, '') == CLIENT
    assert TrustedProxies(['10.0.0.0/8']).find_client(None, Headers({'x-forwarded-for': CLIENT})) is None


@pytest.mark.parametrize(
    ('value', 'client'),
    [
        (f'for={CLIENT}', CLIENT),
        (f'for=1.2.3.4, for={CLIENT};proto=https;by=10.0.0.1', CLIENT),
        (f'proto=https; For="{CLIENT}:80"', CLIENT),
        ('for="[2001:db8::7]:80"', '2001:db8::7'),
        (f'for={CLIENT}, for=10.0.0.2', CLIENT),
        (['for=1.2.3.4', f'for={CLIENT}'], CLIENT),
        (f'for={CLIENT};host="a;for=1.2.3.4"', CLIENT),
        (f'host="a, for=1.2.3.4";for={CLIENT}', CLIENT),
        ('for=1.2.3.4, for=_hidden', PROXY),
        ('for=1.2.3.4, proto=https', PROXY),
        # an open quote must not swallow what the proxy adds
        (f'for="1.2.3.4, for={CLIENT}', PROXY),
        (f'for=1.2.3.4, for="a, for={CLIENT}', PROXY),
        (f'for="1.2.3.4, for="{CLIENT}"', PROXY),
        (f'for="1.2.3.4\\, for="{CLIENT}"', PROXY),
    ],
)
def test_forwarded(value: t.Union[str, t.List[str]], client: str) -> None:
    assert _find(value, header='forwarded') == client


def test_only_the_named_header_counts() -> None:
    headers = Headers({'x-forwarded-for': CLIENT, 'forwarded': 'for=1.2.3.4'})

    assert TrustedProxies([PROXY]).find_client(PROXY, headers) == CLIENT
    assert TrustedProxies([PROXY], header='forwarded').find_client(PROXY, headers) == '1.2.3.4'


@pytest.mark.parametrize('networks', [['10.0.0.1/8'], ['proxy.example'], ['*']])
def test_malformed_network_is_refused(networks: t.List[str]) -> None:
    with pytest.raises(ValueError, match=r'does not appear|has host bits'):
        TrustedProxies(networks)


def test_text_is_not_a_collection_of_networks(is_async: bool) -> None:
    with pytest.raises(TypeError, match='collection'):
        create_server(is_async, trusted_proxies='10.0.0.0/8')


def _limit(server: AnyServer) -> AnyServer:
    server.middleware(RateLimit(Window(1, 60), key='address'))
    server.add(lexicons.PING, returning({'message': 'pong'}))
    return server


def test_made_up_header_does_not_avoid_a_limit(is_async: bool) -> None:
    direct = _limit(create_server(is_async))
    behind = _limit(create_server(is_async, trusted_proxies=[PROXY]))

    for number, status in enumerate([200, 429, 429]):
        fake = f'1.2.3.{number}'
        assert send(direct, 'com.example.ping', headers={'x-forwarded-for': fake}).status == status
        assert send(behind, 'com.example.ping', headers={'x-forwarded-for': fake}).status == status

        headers = {'x-forwarded-for': f'{fake}, {CLIENT}', 'forwarded': f'for={fake}'}
        assert send(behind, 'com.example.ping', headers=headers, client=PROXY).status == status


def test_request_has_the_address_of_the_client(is_async: bool) -> None:
    server = _limit(create_server(is_async, trusted_proxies=TrustedProxies([PROXY])))
    request = create_request(server, 'com.example.ping', headers={'x-forwarded-for': CLIENT}, client=PROXY)
    serve(server, request)

    assert request.client == CLIENT
