"""Sessions of one SQLite file refreshed by several processes."""

import multiprocessing
import os
import signal
import sys
import threading
import time
import typing as t
from multiprocessing.managers import BaseManager
from multiprocessing.process import BaseProcess
from pathlib import Path

import httpx
import pytest
from atproto_oauth import OAuthClient, OAuthSessionData
from atproto_oauth.stores import SQLiteStorage

from tests.test_atproto_oauth.fake_server import DID, FakeServer, fake_id_resolver, make_stale
from tests.test_atproto_oauth.test_client import login

_AUTHKEY = b'test'
_REFRESHES = 5
_TIMEOUT = 30
_LEASE = 30

_Response = t.Tuple[int, t.List[t.Tuple[str, str]], bytes]
_Respond = t.Callable[[str, str, t.List[t.Tuple[str, str]], bytes], _Response]

_spawn = multiprocessing.get_context('spawn')


class _Server:
    """Authorization server every process talks to."""

    def __init__(self) -> None:
        self.fake = FakeServer()
        #: Called after tokens were issued and before they are sent.
        self.on_tokens: t.Optional[t.Callable[[], None]] = None
        self._lock = threading.Lock()

    def respond(self, method: str, url: str, headers: t.List[t.Tuple[str, str]], content: bytes) -> _Response:
        with self._lock:
            response = self.fake.handle(httpx.Request(method, url, headers=headers, content=content))
            on_tokens, self.on_tokens = (
                (self.on_tokens, None) if url.endswith('/oauth/token') else (None, self.on_tokens)
            )

        if on_tokens is not None:
            on_tokens()

        return response.status_code, response.headers.multi_items(), response.content


class _Manager(BaseManager):
    """Gives the processes access to the server in the process of the test."""


class _RemoteManager(BaseManager):
    """Connects to the manager in the process of the test."""


_RemoteManager.register('get_test_server')


def _create_client(respond: _Respond, storage: SQLiteStorage) -> OAuthClient:
    def handle(request: httpx.Request) -> httpx.Response:
        status_code, headers, content = respond(
            request.method, str(request.url), request.headers.multi_items(), request.read()
        )
        return httpx.Response(status_code, headers=headers, content=content)

    return OAuthClient.loopback(
        'http://127.0.0.1/callback',
        'atproto',
        transport=httpx.MockTransport(handle),
        id_resolver=fake_id_resolver(FakeServer()),
        state_store=storage.states,
        session_store=storage.sessions,
        lock=storage.lock,
    )


def _connect(address: str, path: str, lease: float = 30) -> t.Tuple[OAuthClient, SQLiteStorage]:
    manager = _RemoteManager(address, _AUTHKEY)
    manager.connect()
    storage = SQLiteStorage(path, lease=lease)
    return _create_client(getattr(manager, 'get_test_server')().respond, storage), storage  # noqa: B009


def _refresh(address: str, path: str, lease: float, barrier: t.Any, tokens: t.Any) -> None:
    client, _ = _connect(address, path, lease)
    for _ in range(barrier[1]):
        barrier[0].wait(_TIMEOUT)
        tokens.put(client.restore(DID)._data.token_set.access_token)


def _crash_holding_the_lock(path: str) -> None:
    lock = SQLiteStorage(path, lease=_LEASE).lock(DID)
    lock.__enter__()
    os._exit(3)


def _write_sessions(path: str, first: int) -> None:
    storage = SQLiteStorage(path)
    session = OAuthSessionData.from_dict(t.cast('t.Dict[str, t.Any]', storage.sessions.get(DID)))
    for index in range(first, first + 50):
        storage.sessions.set(f'did:plc:{index}', session)


@pytest.fixture
def server() -> _Server:
    return _Server()


@pytest.fixture
def address(server: _Server) -> str:
    _Manager.register('get_test_server', callable=lambda: server, exposed=['respond'])
    listening = _Manager.get_server(_Manager(authkey=_AUTHKEY))
    threading.Thread(target=listening.serve_forever, daemon=True).start()
    return t.cast('str', listening.address)


@pytest.fixture
def path(tmp_path: Path) -> str:
    return str(tmp_path / 'oauth.sqlite3')


@pytest.fixture
def storage(path: str, server: _Server) -> t.Iterator[SQLiteStorage]:
    storage = SQLiteStorage(path)
    login(_create_client(server.respond, storage), server.fake)
    yield storage
    storage.close()


def _get_session(storage: SQLiteStorage) -> OAuthSessionData:
    stored = storage.sessions.get(DID)
    assert stored is not None
    return OAuthSessionData.from_dict(stored)


def _join(*processes: BaseProcess) -> t.List[t.Optional[int]]:
    for process in processes:
        process.join(_TIMEOUT)
        if process.is_alive():
            process.kill()
            process.join()

    return [process.exitcode for process in processes]


def test_processes_refresh_once_and_share_the_tokens(
    server: _Server, address: str, path: str, storage: SQLiteStorage
) -> None:
    # the last one to arrive makes the tokens stale, so every round needs one refresh
    barrier = _spawn.Barrier(3)
    tokens = _spawn.Queue()
    processes = [
        _spawn.Process(target=_refresh, args=(address, path, 30.0, (barrier, _REFRESHES), tokens)) for _ in range(2)
    ]
    for process in processes:
        process.start()

    for count in range(_REFRESHES):
        storage.sessions.set(DID, make_stale(_get_session(storage)))
        barrier.wait(_TIMEOUT)

        used = {tokens.get(timeout=_TIMEOUT) for _ in processes}
        assert used == {_get_session(storage).token_set.access_token}
        assert server.fake.statuses('/oauth/token').count(200) == count + 2

    assert _join(*processes) == [0, 0]


def test_crashed_holder_does_not_block_the_session(
    server: _Server, path: str, storage: SQLiteStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    process = _spawn.Process(target=_crash_holding_the_lock, args=(path,))
    process.start()
    assert _join(process) == [3]
    assert storage._leases.acquire(DID, 'other', _LEASE) is False

    real_time = time.time
    monkeypatch.setattr('atproto_oauth.stores.sqlite.time.time', lambda: real_time() + _LEASE)
    before = _get_session(storage)
    _create_client(server.respond, storage).restore(DID, refresh=True)

    assert _get_session(storage) != before


@pytest.mark.skipif(sys.platform == 'win32', reason='Needs signals that pause a process')
def test_paused_holder_does_not_overwrite_a_newer_session(
    server: _Server, address: str, path: str, storage: SQLiteStorage
) -> None:
    storage.sessions.set(DID, make_stale(_get_session(storage)))
    barrier, tokens = _spawn.Barrier(1), _spawn.Queue()
    process = _spawn.Process(target=_refresh, args=(address, path, 1.0, (barrier, 1), tokens))
    paused = threading.Event()

    def pause() -> None:
        os.kill(t.cast('int', process.pid), signal.SIGSTOP)
        paused.set()

    server.on_tokens = pause
    process.start()
    try:
        assert paused.wait(_TIMEOUT)
        login(_create_client(server.respond, storage), server.fake)
        newer = _get_session(storage)
    finally:
        os.kill(t.cast('int', process.pid), signal.SIGCONT)

    assert tokens.get(timeout=_TIMEOUT) == newer.token_set.access_token
    assert _join(process) == [0]
    assert _get_session(storage) == newer
    assert [grant.revoked for grant in server.fake.grants] == [True, False]


def test_processes_create_and_write_one_file(path: str, storage: SQLiteStorage) -> None:
    processes = [_spawn.Process(target=_write_sessions, args=(path, first)) for first in (0, 50)]
    for process in processes:
        process.start()

    assert _join(*processes) == [0, 0]
    assert all(storage.sessions.get(f'did:plc:{index}') for index in range(100))
