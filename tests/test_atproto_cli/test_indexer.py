import os
import signal
import subprocess
import sys
import time
import typing as t
from pathlib import Path

import pytest

_MODULE = """
import logging
from atproto_indexer import {kind}, AccountEvent
from atproto_indexer._connection import AsyncConnection, Connection, to_async_changes
from atproto_indexer._schedule import Delivery
import asyncio, contextlib, threading

EVENTS = [AccountEvent('did:plc:alice', active=True)]

class Plain(Connection):
    def __init__(self): self.stopped = threading.Event()
    def receive(self, cursor, emit):
        emit(Delivery(1, 'did:plc:alice', contextlib.nullcontext(EVENTS)))
        self.stopped.wait()
    def stop(self): self.stopped.set()
    def close(self): print('closed', flush=True)

class Asynchronous(AsyncConnection):
    async def receive(self, cursor, emit):
        await emit(Delivery(1, 'did:plc:alice', to_async_changes(EVENTS)))
        await asyncio.Event().wait()
    async def stop(self): pass
    async def close(self): print('closed', flush=True)

class Source:
    def connect(self, collections): return Plain()
    def connect_async(self, collections): return Asynchronous()

indexer = {kind}(Source(), max_retries=0)

@indexer.on_account
{prefix}def handle(event):
    print('handled', flush=True)
    {body}
"""


@pytest.fixture(params=['Indexer', 'AsyncIndexer'])
def write_module(request: pytest.FixtureRequest, tmp_path: Path) -> t.Callable[[str], Path]:
    kind: str = request.param

    def write(body: str) -> Path:
        prefix = 'async ' if kind == 'AsyncIndexer' else ''
        tmp_path.joinpath('my_app.py').write_text(_MODULE.format(kind=kind, prefix=prefix, body=body))
        return tmp_path

    return write


def _start(directory: Path, target: str) -> 'subprocess.Popen[str]':
    packages = Path(__file__).resolve().parents[2] / 'packages'
    return subprocess.Popen(  # noqa: S603
        [sys.executable, '-m', 'atproto_cli', 'indexer', 'run', target],
        cwd=directory,
        env={**os.environ, 'PYTHONPATH': str(packages)},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _read_until(process: 'subprocess.Popen[str]', word: str) -> None:
    assert process.stdout is not None
    for line in process.stdout:
        if word in line:
            return

    raise AssertionError(f'{word} was not printed: {process.communicate()[1]}')


@pytest.mark.skipif(sys.platform == 'win32', reason='signals can not be sent')
@pytest.mark.parametrize('number', [signal.SIGINT, signal.SIGTERM])
def test_a_signal_stops_the_indexer_cleanly(write_module: t.Callable[[str], Path], number: int) -> None:
    process = _start(write_module('pass'), 'my_app:indexer')
    _read_until(process, 'handled')
    time.sleep(0.3)
    process.send_signal(number)
    output, errors = process.communicate(timeout=60)

    assert process.returncode == 0, errors
    assert 'closed' in output
    assert 'Stopped: IndexerStats(handled=1' in output


def test_a_failed_handler_ends_the_command_with_its_traceback(write_module: t.Callable[[str], Path]) -> None:
    process = _start(write_module("raise ValueError('disk is full')"), 'my_app:indexer')
    output, errors = process.communicate(timeout=60)

    assert process.returncode == 1
    assert 'closed' in output
    assert 'ValueError: disk is full' in errors
    assert errors.rstrip().endswith('Error: Could not handle AccountEvent of did:plc:alice')


@pytest.mark.parametrize(
    ('target', 'message'),
    [
        ('my_app', 'Pass the indexer as module:indexer'),
        ('no_app:indexer', 'There is no module no_app'),
        ('my_app:Source', 'my_app:Source is not an Indexer or AsyncIndexer'),
        ('my_app:nothing', 'my_app:nothing is not an Indexer or AsyncIndexer'),
    ],
)
def test_a_wrong_target_is_a_usage_error(write_module: t.Callable[[str], Path], target: str, message: str) -> None:
    _, errors = _start(write_module('pass'), target).communicate(timeout=60)

    assert message in errors
    assert 'Traceback' not in errors
