"""Refreshes of a session that another process changes although this one believes to hold the lock."""

import contextlib
import dataclasses
import typing as t
from pathlib import Path

import httpx
import pytest
from atproto_oauth import MemoryStore, OAuthClient, OAuthSessionData
from atproto_oauth import _base as oauth_base
from atproto_oauth.exceptions import TokenRefreshError
from atproto_oauth.stores import AsyncSQLiteStorage, SQLiteStorage
from cryptography.fernet import Fernet

from tests.test_atproto_oauth import test_async_client
from tests.test_atproto_oauth.fake_server import DID, FakeServer, get_stored_session, make_stale, record_deletions
from tests.test_atproto_oauth.test_client import REDIRECT_URI, SCOPE, login, make_client


@contextlib.contextmanager
def _lost_lock(did: str) -> t.Generator[None, None, None]:
    yield


@pytest.fixture(autouse=True)
def _no_refresh_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(oauth_base, 'CONCURRENT_REFRESH_DELAY', 0)


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def storage(tmp_path: Path) -> t.Iterator[SQLiteStorage]:
    storage = SQLiteStorage(tmp_path / 'oauth.sqlite3')
    yield storage
    storage.close()


def _get_session(storage: SQLiteStorage) -> OAuthSessionData:
    stored = storage.sessions.get(DID)
    assert stored is not None
    return OAuthSessionData.from_dict(stored)


class _Process:
    """Client that is paused right after the server refreshed its tokens."""

    def __init__(self, server: FakeServer, storage: SQLiteStorage) -> None:
        self.updated: t.List[str] = []
        self.deleted: t.List[t.Tuple[str, BaseException]] = []
        self.while_paused: t.Optional[t.Callable[[], t.Any]] = None
        self._server = server
        self.client = OAuthClient.loopback(
            REDIRECT_URI,
            SCOPE,
            transport=httpx.MockTransport(self._handle),
            id_resolver=make_client(server)._resolver._id_resolver,
            session_store=storage.sessions,
            lock=_lost_lock,
            on_session_updated=lambda did, _: self.updated.append(did),
            on_session_deleted=record_deletions(self.deleted),
        )

    def _handle(self, request: httpx.Request) -> httpx.Response:
        response = self._server.handle(request)
        if request.url.path == '/oauth/token' and self.while_paused is not None:
            while_paused, self.while_paused = self.while_paused, None
            while_paused()

        return response


@pytest.fixture
def slow(server: FakeServer, storage: SQLiteStorage) -> _Process:
    process = _Process(server, storage)
    login(process.client, server)
    process.updated.clear()
    return process


def test_slow_refresh_does_not_overwrite_a_new_login(
    server: FakeServer, storage: SQLiteStorage, slow: _Process
) -> None:
    other = make_client(server, session_store=storage.sessions)
    slow.while_paused = lambda: login(other, server)

    session = slow.client.restore(DID, refresh=True)

    stored = _get_session(storage)
    assert session._data == stored
    assert stored.token_set.access_token in {grant.access_token for grant in server.grants if not grant.revoked}
    assert [grant.revoked for grant in server.grants] == [True, False]
    assert (slow.updated, slow.deleted) == ([], [])


def test_slow_refresh_does_not_bring_a_deleted_session_back(
    server: FakeServer, storage: SQLiteStorage, slow: _Process
) -> None:
    slow.while_paused = lambda: storage.sessions.delete(DID)

    with pytest.raises(TokenRefreshError, match='deleted by another process'):
        slow.client.restore(DID, refresh=True)

    assert storage.sessions.get(DID) is None
    assert [grant.revoked for grant in server.grants] == [True]
    assert (slow.updated, slow.deleted) == ([], [])


def test_slow_refresh_does_not_revoke_the_login_it_shares(
    server: FakeServer, storage: SQLiteStorage, slow: _Process
) -> None:
    newer = make_stale(_get_session(storage))
    slow.while_paused = lambda: storage.sessions.set(DID, newer)

    assert slow.client.restore(DID, refresh=True)._data == newer
    assert server.revoked_tokens == []


def test_refresh_token_spent_by_another_process_does_not_delete_the_session(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    spent = _get_session(storage).to_dict()
    make_client(server, session_store=storage.sessions).restore(DID, refresh=True)
    refreshed = _get_session(storage)

    read = storage.sessions.get
    reads = iter([spent, spent, spent])

    def read_spent_session_first(key: str) -> t.Optional[t.Dict[str, t.Any]]:
        return next(reads, None) or read(key)

    monkeypatch.setattr(storage.sessions, 'get', read_spent_session_first)

    assert slow.client.restore(DID, refresh=True)._data == refreshed
    assert _get_session(storage) == refreshed
    assert slow.deleted == []


def test_refresh_token_spent_during_a_pause_is_not_sent(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = make_client(server, session_store=storage.sessions)
    verify_issuer_flow = slow.client._verify_issuer_flow

    requests: t.List[int] = []

    def verify_slowly(did: str, issuer: str) -> t.Any:
        other.restore(DID, refresh=True)
        requests.append(server.count('/oauth/token'))
        return verify_issuer_flow(did, issuer)

    monkeypatch.setattr(slow.client, '_verify_issuer_flow', verify_slowly)
    session = slow.client.restore(DID, refresh=True)

    assert session._data == _get_session(storage)
    assert requests == [server.count('/oauth/token')]
    assert slow.deleted == []


def test_session_deleted_during_a_pause_is_not_refreshed(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    verify_issuer_flow = slow.client._verify_issuer_flow

    def delete_first(did: str, issuer: str) -> t.Any:
        storage.sessions.delete(DID)
        return verify_issuer_flow(did, issuer)

    monkeypatch.setattr(slow.client, '_verify_issuer_flow', delete_first)
    requests = server.count('/oauth/token')

    with pytest.raises(TokenRefreshError, match='deleted by another process'):
        slow.client.restore(DID, refresh=True)

    assert server.count('/oauth/token') == requests


def test_spent_refresh_token_is_recognized_with_a_lock_and_a_plain_store(
    server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    store: MemoryStore[OAuthSessionData] = MemoryStore()
    client = make_client(server, session_store=store, lock=_lost_lock)
    login(client, server)
    spent = get_stored_session(store)
    client.restore(DID, refresh=True)
    refreshed = get_stored_session(store)

    reads = iter([spent, spent, spent, refreshed])

    def read(key: str) -> OAuthSessionData:
        return next(reads)

    with monkeypatch.context() as patch:
        patch.setattr(store, 'get', read)
        assert client.restore(DID, refresh=True)._data == refreshed

    assert store.get(DID) == refreshed


def test_new_login_is_not_deleted_for_a_refresh_that_failed(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.grants[0].revoked = True
    other = make_client(server, session_store=SQLiteStorage(storage._database._path).sessions)
    compare_and_set = storage.sessions.compare_and_set

    def log_in_first(key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        login(other, server)
        return compare_and_set(key, expected, value)

    monkeypatch.setattr(storage.sessions, 'compare_and_set', log_in_first)

    session = slow.client.restore(DID, refresh=True)
    assert session._data == _get_session(storage)
    assert server.grants[1].revoked is False
    assert slow.deleted == []


def test_new_login_is_not_deleted_for_rejected_tokens(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    rejected = _get_session(storage)
    newer = make_stale(rejected)
    compare_and_set = storage.sessions.compare_and_set

    def replace_first(key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        storage.sessions.set(DID, newer)
        return compare_and_set(key, expected, value)

    monkeypatch.setattr(storage.sessions, 'compare_and_set', replace_first)
    slow.client._drop_rejected_session(DID, rejected.token_set)

    assert _get_session(storage) == newer
    assert slow.deleted == []


def test_new_login_is_not_deleted_when_refreshed_tokens_can_not_be_stored(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    newer = make_stale(_get_session(storage))
    compare_and_set = storage.sessions.compare_and_set

    def fail_to_store(key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        if value is None:
            return compare_and_set(key, expected, value)

        storage.sessions.set(DID, newer)
        raise OSError('disk full')

    monkeypatch.setattr(storage.sessions, 'compare_and_set', fail_to_store)
    with pytest.raises(OSError, match='disk full'):
        slow.client.restore(DID, refresh=True)

    assert _get_session(storage) == newer
    assert slow.deleted == []


@pytest.mark.parametrize('cipher', [None, Fernet(Fernet.generate_key())])
def test_unreadable_session_is_kept_until_the_next_login(
    server: FakeServer, tmp_path: Path, cipher: t.Optional[Fernet]
) -> None:
    path = tmp_path / 'encrypted.sqlite3'
    readable = SQLiteStorage(path, cipher=Fernet(Fernet.generate_key()))
    login(make_client(server, session_store=readable.sessions), server)
    deleted: t.List[t.Tuple[str, BaseException]] = []
    unreadable = SQLiteStorage(path, cipher=cipher)
    client = make_client(server, session_store=unreadable.sessions, on_session_deleted=record_deletions(deleted))

    with pytest.raises(TokenRefreshError, match='Was the encryption key changed'):
        client.restore(DID)

    assert readable.sessions.get(DID) is not None
    assert deleted == []

    login(client, server)
    assert client.restore(DID, refresh=True).did == DID
    readable.close()
    unreadable.close()


def test_unreadable_session_can_be_revoked(server: FakeServer, tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / 'encrypted.sqlite3', cipher=Fernet(Fernet.generate_key()))
    login(make_client(server, session_store=storage.sessions), server)
    plain = SQLiteStorage(tmp_path / 'encrypted.sqlite3')
    make_client(server, session_store=plain.sessions).revoke(DID)

    assert plain.sessions.get(DID) is None
    storage.close()
    plain.close()


def test_revocation_keeps_a_session_stored_meanwhile(
    server: FakeServer, storage: SQLiteStorage, slow: _Process, monkeypatch: pytest.MonkeyPatch
) -> None:
    newer = dataclasses.replace(make_stale(_get_session(storage)), dpop_jwk={'kty': 'EC'})
    revoke_token_flow = slow.client._revoke_token_flow

    def replace_session(*args: t.Any) -> t.Any:
        storage.sessions.set(DID, newer)
        return revoke_token_flow(*args)

    monkeypatch.setattr(slow.client, '_revoke_token_flow', replace_session)
    slow.client.revoke(DID)

    assert _get_session(storage) == newer
    assert slow.deleted == []


def test_current_session_is_deleted_when_it_was_revoked(
    server: FakeServer, storage: SQLiteStorage, slow: _Process
) -> None:
    server.grants[0].revoked = True

    with pytest.raises(TokenRefreshError):
        slow.client.restore(DID, refresh=True)

    assert storage.sessions.get(DID) is None
    assert [did for did, _ in slow.deleted] == [DID]


@pytest.mark.asyncio
async def test_async_client_works_on_a_storage(server: FakeServer, tmp_path: Path) -> None:
    storage = AsyncSQLiteStorage(tmp_path / 'oauth.sqlite3')
    client = test_async_client.make_client(
        server, state_store=storage.states, session_store=storage.sessions, lock=storage.lock
    )
    await test_async_client.login(client, server)
    first = await storage.sessions.get(DID)

    session = await client.restore(DID, refresh=True)
    assert await storage.sessions.get(DID) == session._data.to_dict() != first

    await client.revoke(DID)
    assert await storage.sessions.get(DID) is None
    with storage._storage._database.connect() as connection:
        assert connection.execute('SELECT * FROM oauth_state UNION ALL SELECT * FROM oauth_lock').fetchall() == []

    await storage.close()


def _get_login_id(client: OAuthClient) -> t.Optional[str]:
    return get_stored_session(client._session_store).login_id


def test_login_id_lasts_until_the_session_is_deleted() -> None:
    server = FakeServer()
    client = make_client(server, session_store=MemoryStore())
    login(client, server)
    first = _get_login_id(client)
    assert first

    client.restore(DID, refresh=True)
    assert _get_login_id(client) == first
    assert login(client, server).session._data.login_id == first

    client.revoke(DID)
    assert login(client, server).session._data.login_id not in (None, first)


def test_session_stored_without_login_id() -> None:
    server = FakeServer()
    client = make_client(server, session_store=MemoryStore())
    data = login(client, server).session._data.to_dict()
    del data['login_id']

    assert OAuthSessionData.from_dict(data).login_id is None
