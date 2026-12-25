"""The examples of the server guide work as they are printed, one after another."""

import os
import re
import socket
import subprocess
import sys
import typing as t
from pathlib import Path

import httpx
import pytest
from atproto_client import Client
from atproto_client.request import Request
from atproto_server import XrpcServer
from atproto_testing import Identities, test_client

from tests.test_atproto_server.helpers import call, read_json

_GUIDE = Path(__file__).parents[2] / 'docs' / 'source' / 'guides' / 'server.md'
_EXAMPLES = re.findall(r'```python\n(.*?)```', _GUIDE.read_text(encoding='UTF-8'), re.DOTALL)


class _FakeRedis:
    def __init__(self, *_: object, **options: object) -> None:
        self.calls = 0

    def eval(self, *_: object) -> t.List[int]:
        self.calls += 1
        return [self.calls, 1000]


@pytest.fixture
def guide(monkeypatch: pytest.MonkeyPatch) -> t.Dict[str, t.Any]:
    monkeypatch.setattr('atproto_server.middleware.rate_limit_stores.connect', _FakeRedis)
    namespace: t.Dict[str, t.Any] = {'__name__': 'example'}
    for example in _EXAMPLES:
        exec(compile(example, str(_GUIDE), 'exec'), namespace)  # noqa: S102

    return namespace


def test_tests_of_the_guide_pass(guide: t.Dict[str, t.Any]) -> None:
    tests = [value for name, value in guide.items() if name.startswith('test_') and name != 'test_client']
    assert len(tests) == 3
    for test in tests:
        test()


def test_server_of_the_guide(guide: t.Dict[str, t.Any]) -> None:
    server = guide['server']
    response = call(server, 'app.bsky.actor.getProfile', 'actor=alice.example.com')

    assert read_json(response)['handle'] == 'alice.example.com'
    assert response.headers['server-timing'].startswith('app;dur=')
    assert response.headers['cache-control'] == 'public, max-age=60'
    assert response.headers['ratelimit-policy'] == '10;w=1'
    assert response.headers['access-control-allow-origin'] == '*'
    assert response.headers['x-request-id']


def test_exception_of_the_guide_is_explained(guide: t.Dict[str, t.Any]) -> None:
    server = guide['server']

    def fail(*_: object) -> t.NoReturn:
        raise guide['QuotaError']

    server.add(guide['models'].AppBskyActorGetPreferences, fail)
    assert read_json(call(server, 'app.bsky.actor.getPreferences'))['error'] == 'QuotaExceeded'


def test_shared_limit_of_the_guide(guide: t.Dict[str, t.Any]) -> None:
    server = guide['XrpcServer']()
    server.middleware(guide['limit'])
    server.add(guide['models'].ComAtprotoIdentityResolveHandle, guide['resolve_handle'])

    response = call(server, 'com.atproto.identity.resolveHandle', 'handle=alice.example.com')
    assert read_json(response) == {'did': 'did:plc:abc'}
    assert response.headers['ratelimit-remaining'] == '2999'


def test_audiences_of_the_guide(guide: t.Dict[str, t.Any]) -> None:
    identities = Identities()
    alice = identities.create('alice.test')
    server = XrpcServer()
    auth = guide['auth'].with_resolver(identities.resolver)
    server.add(guide['models'].AppBskyGraphMuteActor, guide['mute_actor'], auth=auth)

    for number, audience in enumerate((guide['DID'], f'{guide["DID"]}#my_app')):
        token = alice.create_service_token(audience, 'app.bsky.graph.muteActor')
        client = test_client(server, headers={'Authorization': f'Bearer {token}'})
        client.app.bsky.graph.mute_actor({'actor': f'did:plc:{number}'})
        assert (alice.did, f'did:plc:{number}') in guide['MUTES']


def test_call_through_a_pds(guide: t.Dict[str, t.Any]) -> None:
    requests: t.List[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200)

    guide['mute'](Client('https://pds.test', Request(transport=httpx.MockTransport(answer))), 'did:plc:def')
    assert [request.headers['atproto-proxy'] for request in requests] == [f'{guide["DID"]}#my_app']
    assert [service['id'] for service in guide['document'].to_dict()['service']] == ['#my_app']
    assert '/.well-known/did.json' in guide['server'].http_routes


_SHOW_CLIENT = """
from atproto_server import XrpcServer
from atproto_server.http import XrpcResponse

server = XrpcServer(trusted_proxies=[{proxy!r}])
server.http_routes['/client'] = lambda request: XrpcResponse(body=str(request.client).encode())
app = server.wsgi()
"""


@pytest.mark.parametrize(('proxy', 'client'), [('127.0.0.1', '203.0.113.7'), ('10.0.0.1', '127.0.0.1')])
def test_address_of_the_client_behind_waitress(proxy: str, client: str, tmp_path: Path) -> None:
    pytest.importorskip('waitress')
    (tmp_path / 'module.py').write_text(_SHOW_CLIENT.format(proxy=proxy))
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        address = f'127.0.0.1:{probe.getsockname()[1]}'

    (command,) = re.findall(r'^waitress-serve (.*)$', _GUIDE.read_text(encoding='UTF-8'), re.MULTILINE)
    arguments = command.replace('127.0.0.1:8000', address).split()
    environment = {**os.environ, 'PYTHONPATH': os.pathsep.join([str(tmp_path), *filter(None, sys.path)])}
    process = subprocess.Popen([sys.executable, '-m', 'waitress', *arguments], env=environment)  # noqa: S603
    try:
        response = _get(f'http://{address}/client', {'X-Forwarded-For': '6.6.6.6, 203.0.113.7'})
    finally:
        process.kill()
        process.wait()

    assert response.text == client


def _get(url: str, headers: t.Dict[str, str]) -> httpx.Response:
    """Send a request as soon as the server listens."""
    transport = httpx.HTTPTransport(retries=8)  # waits half a second, then twice as long each time
    with httpx.Client(transport=transport, trust_env=False) as client:
        return client.get(url, headers=headers)
