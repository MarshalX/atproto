import os
import socket
import subprocess
import sys
import time
import typing as t
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

_EXAMPLES = Path(__file__).parents[3] / 'examples' / 'server_frameworks'
_NAMES = sorted(path.stem for path in _EXAMPLES.glob('*_app.py'))
_TIMEOUT = 60
_NSID = 'com.atproto.identity.resolveHandle'


@contextmanager
def _running(name: str) -> t.Generator[httpx.Client, None, None]:
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]

    paths = os.pathsep.join(path for path in sys.path if path)
    process = subprocess.Popen(  # noqa: S603
        [sys.executable, str(_EXAMPLES / f'{name}.py')], env={**os.environ, 'PORT': str(port), 'PYTHONPATH': paths}
    )
    with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False, timeout=_TIMEOUT) as client:
        try:
            _wait_until_ready(process, client)
            yield client
        finally:
            process.kill()
            process.wait()


def _wait_until_ready(process: 'subprocess.Popen[bytes]', client: httpx.Client) -> None:
    deadline = time.monotonic() + _TIMEOUT
    while time.monotonic() < deadline:
        assert process.poll() is None, 'the example stopped'
        try:
            client.get('/xrpc/_health')
        except httpx.TransportError:
            time.sleep(0.1)
        else:
            return

    pytest.fail('the example did not start')


def test_examples_are_found() -> None:
    assert len(_NAMES) == 13


@pytest.mark.parametrize('name', _NAMES)
def test_example(name: str) -> None:
    pytest.importorskip(name[: -len('_app')])
    if 'waitress' in (_EXAMPLES / f'{name}.py').read_text():
        pytest.importorskip('waitress')

    with _running(name) as client:
        found = client.get(f'/xrpc/{_NSID}?handle=alice.example.com')
        unknown = client.get(f'/xrpc/{_NSID}?handle=bob.example.com')
        anonymous = client.get('/me')
        user = client.get('/me', headers={'authorization': 'Bearer secret-token'})

    assert found.json() == {'did': 'did:plc:abc'}
    assert (unknown.status_code, unknown.json()['error']) == (400, 'HandleNotFound')
    assert anonymous.status_code == 401
    assert (user.status_code, user.text.strip('"')) == (200, 'alice')
