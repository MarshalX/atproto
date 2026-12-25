"""The examples of the OAuth guide work as they are printed."""

import ast
import importlib
import json
import re
import typing as t
from pathlib import Path

import httpx
import pytest
from atproto_crypto.jwk import generate_p256_jwk
from atproto_oauth import AsyncOAuthClient, OAuthClient
from atproto_oauth.stores import SQLiteStorage
from cryptography.fernet import Fernet

from tests.test_atproto_oauth.fake_redis import FakeRedis
from tests.test_atproto_oauth.fake_server import DID, HANDLE, FakeServer, async_fake_id_resolver, fake_id_resolver
from tests.test_atproto_server.conformance.harness import serve_asgi

_GUIDE = Path(__file__).parents[2] / 'docs' / 'source' / 'guides' / 'oauth.md'
_EXAMPLES = re.findall(r'```python\n(.*?)```', _GUIDE.read_text(encoding='UTF-8'), re.DOTALL)


def _find_example(text: str) -> str:
    (example,) = (example for example in _EXAMPLES if text in example)
    return t.cast('str', example)


def _run_example(text: str, **names: object) -> t.Dict[str, t.Any]:
    namespace: t.Dict[str, t.Any] = {'__name__': 'example', **names}
    exec(compile(_find_example(text), str(_GUIDE), 'exec'), namespace)  # noqa: S102
    return namespace


def _use_server(patch: pytest.MonkeyPatch, client_type: t.Any, **options: object) -> None:
    create = client_type.__init__

    def create_with_options(self: object, *args: t.Any, **kwargs: t.Any) -> None:
        create(self, *args, **{**kwargs, **options})

    patch.setattr(client_type, '__init__', create_with_options)


def _connect(*_: object) -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeServer:
    """Replace everything outside of the examples."""
    monkeypatch.setenv('OAUTH_PRIVATE_JWK', json.dumps(generate_p256_jwk('key-1')))
    monkeypatch.setenv('COOKIE_SECRET', 'a-secret-for-tests-of-32-characters!')
    monkeypatch.setenv('REDIS_URL', 'redis://redis.test')
    monkeypatch.setattr('atproto_oauth.stores.redis.connect', _connect)

    server = FakeServer()
    _use_server(monkeypatch, OAuthClient, transport=server.transport, id_resolver=fake_id_resolver(server))
    _use_server(monkeypatch, AsyncOAuthClient, transport=server.transport, id_resolver=async_fake_id_resolver(server))
    return server


@pytest.mark.parametrize('example', _EXAMPLES)
def test_examples_are_valid_python(example: str) -> None:
    compile(example, str(_GUIDE), 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)


def test_names_that_examples_import_exist() -> None:
    for example in _EXAMPLES:
        for node in ast.walk(compile(example, '', 'exec', ast.PyCF_ONLY_AST | ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('atproto'):
                if '.ext.' in node.module:
                    continue

                module = importlib.import_module(node.module)
                assert [alias.name for alias in node.names if not hasattr(module, alias.name)] == []


def test_flask_website(server: FakeServer) -> None:
    pytest.importorskip('flask')
    example = _run_example('ext.flask')
    server.client_jwks = example['oauth_client'].jwks
    browser = example['app'].test_client()
    address = {'base_url': 'https://app.example.com'}

    assert 'action="/oauth/login"' in browser.get('/', **address).text
    assert browser.get('/home', **address).status_code == 401

    started = browser.post('/oauth/login', data={'identifier': HANDLE}, **address)
    params = server.approve(started.headers['location'])
    finished = browser.get('/oauth/callback', query_string=params, **address)
    assert finished.headers['location'] == '/home'
    assert DID in browser.get('/home', **address).text

    browser.post('/oauth/logout', **address)
    assert browser.get('/home', **address).status_code == 401


def test_fastapi_website(server: FakeServer) -> None:
    pytest.importorskip('fastapi')
    app = _run_example('ext.fastapi')['app']
    with serve_asgi(app) as url, httpx.Client(base_url=url) as browser:
        assert browser.get('/me').status_code == 401

        started = browser.post('/oauth/login', data={'identifier': HANDLE})
        finished = browser.get('/oauth/callback', params=server.approve(started.headers['location']))
        assert finished.headers['location'] == '/me'
        assert browser.get('/me').json() == {'did': DID}


def test_redis_storage(server: FakeServer) -> None:
    client = _run_example("RedisStorage('redis://localhost", OAuthClient=OAuthClient)['oauth_client']

    result = client.callback(server.approve(client.authorize(HANDLE)))
    assert client.restore(DID).did == result.session.did


def test_encryption_of_an_existing_store(server: FakeServer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    key = Fernet.generate_key()
    monkeypatch.setenv('STORAGE_KEY', key.decode())
    monkeypatch.chdir(tmp_path)

    def create_client(storage: SQLiteStorage) -> OAuthClient:
        return OAuthClient.loopback(state_store=storage.states, session_store=storage.sessions, lock=storage.lock)

    plain = SQLiteStorage('oauth.sqlite3')
    client = create_client(plain)
    client.callback(server.approve(client.authorize(HANDLE)))
    plain.close()

    migrating: SQLiteStorage = _run_example('class MigratingCipher')['storage']
    create_client(migrating).restore(DID, refresh=True)
    migrating.close()

    encrypted = SQLiteStorage('oauth.sqlite3', cipher=Fernet(key))
    assert create_client(encrypted).restore(DID).did == DID
    encrypted.close()
