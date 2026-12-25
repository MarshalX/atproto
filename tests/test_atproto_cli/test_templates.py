import json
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
from atproto_cli import atproto_cli
from atproto_crypto.jwk import generate_p256_jwk
from click.testing import CliRunner

_PATHS = os.pathsep.join(path for path in sys.path if path)
_TIMEOUT = 60


def _create(kind: str, directory: Path) -> None:
    result = CliRunner().invoke(atproto_cli, ['new', kind, str(directory)])
    assert result.exit_code == 0, result.output


def _get_environment(**variables: str) -> t.Dict[str, str]:
    return {**os.environ, 'PYTHONPATH': _PATHS, **variables}


def _run_tests(directory: Path) -> None:
    command = [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--rootdir', str(directory)]
    result = subprocess.run(  # noqa: S603
        command,
        cwd=directory,
        env=_get_environment(),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT * 2,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@contextmanager
def _running(directory: Path, **variables: str) -> t.Generator[str, None, None]:
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]

    environment = _get_environment(PORT=str(port), **variables)
    process = subprocess.Popen([sys.executable, 'app.py'], cwd=directory, env=environment)
    url = f'http://127.0.0.1:{port}'
    try:
        _wait_until_ready(process, url)
        yield url
    finally:
        process.kill()
        process.wait()


def _wait_until_ready(process: 'subprocess.Popen[bytes]', url: str) -> None:
    deadline = time.monotonic() + _TIMEOUT
    while time.monotonic() < deadline:
        assert process.poll() is None, 'the server stopped'
        try:
            httpx.get(f'{url}/xrpc/_health', trust_env=False)
        except httpx.TransportError:
            time.sleep(0.1)
        else:
            return

    pytest.fail('the server did not start')


def test_service(tmp_path: Path) -> None:
    pytest.importorskip('waitress')
    _create('service', tmp_path / 'project')

    _run_tests(tmp_path / 'project')
    with _running(tmp_path / 'project') as url:
        response = httpx.get(f'{url}/xrpc/com.example.getGreeting?name=Bob', trust_env=False)
        document = httpx.get(f'{url}/.well-known/did.json', trust_env=False).json()

    assert response.json() == {'text': 'Hello, Bob!'}
    assert (document['id'], document['service'][0]['id']) == ('did:web:example.com', '#greeter')


def test_label_with_an_invalid_uri(tmp_path: Path) -> None:
    _create('labeler', tmp_path / 'project')

    variables = {'LABELER_DID': 'did:web:labeler.example.com', 'LABELER_KEY': json.dumps(generate_p256_jwk())}
    result = subprocess.run(
        [sys.executable, 'label.py', 'add', 'not a uri', 'spam'],
        cwd=tmp_path / 'project',
        env=_get_environment(**variables),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
        check=False,
    )

    assert result.returncode == 2
    assert 'label.py: error:' in result.stderr
    assert 'Traceback' not in result.stderr


@pytest.mark.parametrize('kind', ['service', 'labeler'])
def test_databases_are_not_committed(kind: str, tmp_path: Path) -> None:
    _create(kind, tmp_path / 'project')

    assert '*.db' in (tmp_path / 'project' / '.gitignore').read_text().splitlines()


def test_labeler(tmp_path: Path) -> None:
    pytest.importorskip('uvicorn')
    _create('labeler', tmp_path / 'project')

    _run_tests(tmp_path / 'project')
    variables = {'LABELER_DID': 'did:web:labeler.example.com', 'LABELER_KEY': json.dumps(generate_p256_jwk())}
    with _running(tmp_path / 'project', **variables) as url:
        subprocess.run(
            [sys.executable, 'label.py', 'add', 'did:plc:abc', 'spam'],
            cwd=tmp_path / 'project',
            env=_get_environment(**variables),
            check=True,
            timeout=_TIMEOUT,
        )
        response = httpx.get(f'{url}/xrpc/com.atproto.label.queryLabels?uriPatterns=*', trust_env=False)

    assert [(label['uri'], label['val']) for label in response.json()['labels']] == [('did:plc:abc', 'spam')]


@pytest.mark.parametrize('kind', ['service', 'labeler'])
def test_existing_files_are_kept(kind: str, tmp_path: Path) -> None:
    (tmp_path / 'app.py').write_text('mine')
    result = CliRunner().invoke(atproto_cli, ['new', kind, str(tmp_path)])

    assert result.exit_code == 1
    assert 'not empty' in result.output
    assert [path.name for path in tmp_path.iterdir()] == ['app.py']
    assert (tmp_path / 'app.py').read_text() == 'mine'


def test_help_names_the_feed_template() -> None:
    assert 'bluesky-feed-generator' in CliRunner().invoke(atproto_cli, ['new', '--help']).output
