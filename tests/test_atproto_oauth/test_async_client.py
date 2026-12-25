import asyncio
import contextlib
import typing as t
from pathlib import Path

import anyio
import httpx
import pytest
from atproto_crypto.jwk import generate_p256_jwk
from atproto_oauth import AsyncOAuthClient, MemoryStore, OAuthCallbackResult, OAuthSessionData
from atproto_oauth.exceptions import (
    AuthMethodUnsatisfiableError,
    OAuthCallbackError,
    OAuthError,
    OAuthResponseError,
    TokenRefreshError,
    TokenRevokedError,
    UnsupportedAuthServerError,
)
from atproto_oauth.stores import SQLiteStorage
from cryptography.fernet import Fernet

from tests.test_atproto_oauth.fake_server import (
    BOB_DID,
    DID,
    HANDLE,
    ISSUER,
    PDS,
    VICTIM_DID,
    Account,
    AsyncFakeIdResolver,
    FakeServer,
    async_fake_id_resolver,
    get_stored_session,
    make_stale,
    record_causes,
)

REDIRECT_URI = 'http://127.0.0.1:8765/callback'
SCOPE = 'atproto transition:generic'


def make_client(server: FakeServer, **kwargs: t.Any) -> AsyncOAuthClient:
    kwargs.setdefault('id_resolver', AsyncFakeIdResolver(server))
    return AsyncOAuthClient.loopback(REDIRECT_URI, SCOPE, transport=server.transport, **kwargs)


async def login(
    client: AsyncOAuthClient, server: FakeServer, identifier: str = HANDLE, **kwargs: t.Any
) -> OAuthCallbackResult[t.Any]:
    return await client.callback(server.approve(await client.authorize(identifier, **kwargs)))


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture(autouse=True)
def _no_refresh_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_oauth._base.CONCURRENT_REFRESH_DELAY', 0)


@pytest.mark.asyncio
async def test_loopback_login(server: FakeServer) -> None:
    client = make_client(server)

    result = await login(client, server, state='app-state')

    assert result.state == 'app-state'
    assert result.session.did == DID
    assert result.session.pds_endpoint == PDS
    info = await result.session.get_token_info()
    assert (info.sub, info.iss, info.aud, info.scope) == (DID, ISSUER, PDS, SCOPE)
    assert server.statuses('/oauth/par') == [400, 201]

    await client.close()


@pytest.mark.asyncio
async def test_confidential_client_and_key_removal(server: FakeServer) -> None:
    store: MemoryStore[OAuthSessionData] = MemoryStore()
    key = generate_p256_jwk(kid='key-1')

    def make(keys: t.List[t.Dict[str, t.Any]]) -> AsyncOAuthClient:
        client = AsyncOAuthClient.confidential(
            'https://app.test/client-metadata.json',
            'https://app.test/callback',
            SCOPE,
            keys,
            session_store=store,
            transport=server.transport,
            id_resolver=async_fake_id_resolver(server),
        )
        server.client_jwks = client.jwks
        return client

    client = make([key])
    await login(client, server)
    await client.restore(DID, refresh=True)
    assert server.statuses('/oauth/token') == [200, 200]

    with pytest.raises(AuthMethodUnsatisfiableError):
        await make([generate_p256_jwk(kid='key-2')]).restore(DID, refresh=True)

    assert store.get(DID) is None


@pytest.mark.asyncio
async def test_asynchronous_stores_and_callbacks(server: FakeServer) -> None:
    class AsyncDictStore:
        def __init__(self) -> None:
            self.data: t.Dict[str, t.Any] = {}

        async def get(self, key: str) -> t.Any:
            await asyncio.sleep(0)
            return self.data.get(key)

        async def set(self, key: str, value: t.Any) -> None:
            await asyncio.sleep(0)
            self.data[key] = value.to_dict()

        async def delete(self, key: str) -> None:
            await asyncio.sleep(0)
            self.data.pop(key, None)

    states, sessions = AsyncDictStore(), AsyncDictStore()
    events: t.List[str] = []

    async def on_updated(did: str, data: OAuthSessionData) -> None:
        events.append(f'updated:{did}')

    def on_deleted(did: str, cause: BaseException) -> None:
        events.append(f'deleted:{type(cause).__name__}')

    client = make_client(
        server,
        state_store=states,
        session_store=sessions,
        on_session_updated=on_updated,
        on_session_deleted=on_deleted,
    )

    await login(client, server)
    assert states.data == {}
    assert sessions.data[DID]['token_set']['sub'] == DID

    await client.restore(DID, refresh=True)
    await client.revoke(DID)

    assert sessions.data == {}
    assert events == [f'updated:{DID}', f'updated:{DID}', 'deleted:TokenRevokedError']


@pytest.mark.asyncio
async def test_callback_errors(server: FakeServer) -> None:
    client = make_client(server)

    with pytest.raises(OAuthCallbackError) as e:
        await client.callback(server.deny(await client.authorize(HANDLE, state='app-state')))

    assert e.value.state == 'app-state'
    assert e.value.error == 'access_denied'

    params = server.approve(await client.authorize(HANDLE))
    await client.callback(params)
    with pytest.raises(OAuthCallbackError, match='Unknown authorization request'):
        await client.callback(params)

    params = server.approve(await client.authorize(HANDLE))
    with pytest.raises(OAuthCallbackError, match='another issuer'):
        await client.callback({**params, 'iss': 'https://evil.test'})


@pytest.mark.asyncio
async def test_token_response_is_validated_and_tokens_revoked(server: FakeServer) -> None:
    client = make_client(server)
    server.token_response_overrides = {'token_type': 'Bearer'}

    with pytest.raises(OAuthCallbackError, match='token type'):
        await login(client, server)

    assert len(server.revoked_tokens) == 1


@pytest.mark.asyncio
async def test_unexpected_or_foreign_account_is_rejected(server: FakeServer) -> None:
    server.accounts[BOB_DID] = Account(BOB_DID, 'bob.test', PDS)
    server.accounts[VICTIM_DID] = Account(VICTIM_DID, 'victim.test', 'https://other-pds.test')
    client = make_client(server)

    with pytest.raises(OAuthCallbackError, match='not the expected'):
        await client.callback(server.approve(await client.authorize(HANDLE), sub=BOB_DID))

    with pytest.raises(OAuthCallbackError):
        await client.callback(server.approve(await client.authorize(PDS), sub=VICTIM_DID))

    assert len(server.revoked_tokens) == 2
    assert client._session_store.get(BOB_DID) is None
    assert client._session_store.get(VICTIM_DID) is None


@pytest.mark.asyncio
async def test_new_login_replaces_and_revokes_the_previous_session(server: FakeServer) -> None:
    deleted: t.List[BaseException] = []
    client = make_client(server, on_session_deleted=record_causes(deleted))

    await login(client, server)
    first_token = get_stored_session(client._session_store).token_set.access_token
    await login(client, server)

    assert server.revoked_tokens == [first_token]
    assert [type(cause) for cause in deleted] == [TokenRevokedError]


@pytest.mark.asyncio
async def test_refresh_behaviour(server: FakeServer) -> None:
    client = make_client(server)
    session = (await login(client, server)).session

    await client.restore(DID)
    assert server.count('/oauth/token') == 1

    server.expires_in = 5
    await client.restore(DID, refresh=True)
    server.expires_in = 3600
    await client.restore(DID)
    assert server.count('/oauth/token') == 3

    server.forced_responses['/oauth/token'] = httpx.Response(503, text='down')
    with pytest.raises(OAuthResponseError):
        await session.get_token_info(True)

    assert client._session_store.get(DID) is not None
    del server.forced_responses['/oauth/token']

    server.grants[-1].revoked = True
    with pytest.raises(TokenRefreshError, match='Invalid refresh token'):
        await session.get_token_info(True)

    assert client._session_store.get(DID) is None

    with pytest.raises(TokenRefreshError, match='No session is stored'):
        await client.restore(DID)


@pytest.mark.asyncio
async def test_refresh_adopts_tokens_refreshed_by_another_process(
    server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    store: MemoryStore[OAuthSessionData] = MemoryStore()
    first = make_client(server, session_store=store)
    second = make_client(server, session_store=store)

    session = (await login(first, server)).session
    stale = get_stored_session(store)
    await second.restore(DID, refresh=True)
    fresh = get_stored_session(store)
    store.set(DID, stale)

    # this process reads the stale session, fails to refresh, then finds what the other one stored
    reads = iter([stale, stale, stale, fresh])

    def read(key: str) -> OAuthSessionData:
        return next(reads)

    monkeypatch.setattr(store, 'get', read)

    assert (await session.get_token_info(True)).sub == DID
    assert session._data == fresh


@pytest.mark.asyncio
async def test_concurrent_restores_refresh_once_under_an_external_lock(server: FakeServer) -> None:
    held: t.List[str] = []

    @contextlib.asynccontextmanager
    async def lock(did: str) -> t.AsyncGenerator[None, None]:
        held.append('enter')
        yield
        held.append('exit')

    client = make_client(server, lock=lock)
    await login(client, server)

    client._session_store.set(DID, make_stale(get_stored_session(client._session_store)))
    held.clear()

    sessions = await asyncio.gather(*[client.restore(DID) for _ in range(16)])

    assert {session.did for session in sessions} == {DID}
    assert server.count('/oauth/token') == 2
    assert held == ['enter', 'exit'] * 16
    assert len(client._locks) == 0


@pytest.mark.asyncio
async def test_invalid_server_metadata(server: FakeServer) -> None:
    server.server_metadata_overrides = {'issuer': 'https://evil.test'}

    with pytest.raises(UnsupportedAuthServerError):
        await make_client(server).authorize(HANDLE)


@pytest.mark.asyncio
async def test_restore_by_handle(server: FakeServer) -> None:
    client = make_client(server)
    await login(client, server)

    assert (await client.restore(HANDLE)).did == DID


@pytest.mark.asyncio
async def test_abandoned_authorizations_are_bounded(server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_oauth.async_client.DEFAULT_MAX_PENDING_AUTHORIZATIONS', 3)
    client = make_client(server)

    urls = [await client.authorize(HANDLE) for _ in range(5)]

    assert len(client._state_store._values) == 3
    with pytest.raises(OAuthCallbackError, match='Unknown authorization request'):
        await client.callback(server.approve(urls[0]))


@pytest.mark.asyncio
async def test_every_session_operation_takes_the_external_lock(server: FakeServer) -> None:
    held: t.List[str] = []

    @contextlib.asynccontextmanager
    async def lock(did: str) -> t.AsyncGenerator[None, None]:
        held.append(did)
        yield

    client = make_client(server, lock=lock)

    await login(client, server)
    assert held == [DID]

    await client._drop_rejected_session(DID, get_stored_session(client._session_store).token_set)
    await client.revoke(DID)
    assert held == [DID, DID, DID]


class _SlowTokens:
    """Client whose authorization server spends a refresh token long before its answer arrives."""

    def __init__(self, server: FakeServer) -> None:
        self.spent = asyncio.Event()
        self.answer = asyncio.Event()
        self.answer.set()
        self.store: MemoryStore[OAuthSessionData] = MemoryStore()
        self._server = server
        self.client = AsyncOAuthClient.loopback(
            REDIRECT_URI,
            SCOPE,
            transport=httpx.MockTransport(self._handle),
            id_resolver=async_fake_id_resolver(server),
            session_store=self.store,
        )

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        response = self._server.handle(request)
        if request.url.path == '/oauth/token':
            self.spent.set()
            await self.answer.wait()

        return response

    async def log_in(self) -> None:
        await login(self.client, self._server)
        self.spent.clear()
        self.answer.clear()


@pytest.mark.asyncio
@pytest.mark.parametrize('is_scope', [False, True])
async def test_cancelled_refresh_is_stored(server: FakeServer, is_scope: bool) -> None:
    slow = _SlowTokens(server)
    await slow.log_in()
    before = get_stored_session(slow.store)

    if is_scope:
        async with anyio.create_task_group() as group:
            group.start_soon(slow.client.restore, DID, True)
            await slow.spent.wait()
            group.cancel_scope.cancel()
    else:
        task = asyncio.ensure_future(slow.client.restore(DID, refresh=True))
        await slow.spent.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert get_stored_session(slow.store) == before
    slow.answer.set()
    await slow.client.close()

    assert get_stored_session(slow.store) != before
    assert not slow.client._tasks
    assert len(slow.client._locks) == 0
    other = make_client(server, session_store=slow.store)
    assert (await other.restore(DID, refresh=True)).did == DID


@pytest.mark.asyncio
async def test_cancelled_caller_that_waits_for_the_lock_refreshes_nothing(server: FakeServer) -> None:
    slow = _SlowTokens(server)
    await slow.log_in()
    first = asyncio.ensure_future(slow.client.restore(DID, refresh=True))
    await slow.spent.wait()
    second = asyncio.ensure_future(slow.client.restore(DID, refresh=True))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    second.cancel()
    requests = server.count('/oauth/token')

    slow.answer.set()
    await first
    await slow.client.close()
    assert second.cancelled()
    assert server.count('/oauth/token') == requests


def test_loop_that_closes_during_a_refresh_does_not_lock_the_account(server: FakeServer) -> None:
    async def start() -> _SlowTokens:
        slow = _SlowTokens(server)
        await slow.log_in()
        task = asyncio.ensure_future(slow.client.restore(DID, refresh=True))
        await slow.spent.wait()
        task.cancel()
        await asyncio.wait([task])
        return slow

    async def restore(slow: _SlowTokens) -> None:
        await asyncio.wait_for(slow.client.restore(DID, refresh=False), 5)
        await slow.client.close()

    loop = asyncio.new_event_loop()
    slow = loop.run_until_complete(start())
    (abandoned,) = slow.client._tasks
    loop.close()

    asyncio.run(restore(slow))
    assert not abandoned.done()


@pytest.mark.asyncio
async def test_fresh_session_is_restored_without_the_lock(server: FakeServer) -> None:
    client = make_client(server)
    await login(client, server)

    async with client._session_lock(DID):
        assert (await asyncio.wait_for(client.restore(DID), 5)).did == DID


@pytest.mark.asyncio
@pytest.mark.parametrize('waits_for', ['tokens', 'lock'])
async def test_cancelled_callback_stores_the_session(server: FakeServer, waits_for: str) -> None:
    slow = _SlowTokens(server)
    await slow.log_in()
    before = get_stored_session(slow.store)
    params = server.approve(await slow.client.authorize(HANDLE))
    if waits_for == 'lock':
        slow.answer.set()

    async with slow.client._session_lock(DID):
        task = asyncio.ensure_future(slow.client.callback(params))
        await slow.spent.wait()
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert get_stored_session(slow.store) == before

    slow.answer.set()
    await slow.client.close()
    assert get_stored_session(slow.store).token_set.access_token == server.grants[1].access_token


@pytest.mark.asyncio
async def test_callback_that_gets_no_lock_revokes_its_tokens(server: FakeServer) -> None:
    @contextlib.asynccontextmanager
    async def lock(did: str) -> t.AsyncGenerator[None, None]:
        if is_busy:
            raise OAuthError('Timed out')

        yield

    is_busy = False
    client = make_client(server, lock=lock)
    await login(client, server)
    before = get_stored_session(client._session_store)

    is_busy = True
    with pytest.raises(OAuthError, match='Timed out'):
        await login(client, server)

    assert [grant.revoked for grant in server.grants] == [False, True]
    assert get_stored_session(client._session_store) == before


@pytest.mark.asyncio
async def test_callback_with_a_request_encrypted_with_another_key(server: FakeServer, tmp_path: Path) -> None:
    def create_client() -> AsyncOAuthClient:
        storage = SQLiteStorage(tmp_path / 'oauth.sqlite3', cipher=Fernet(Fernet.generate_key()))
        return make_client(server, state_store=storage.states)

    params = server.approve(await create_client().authorize(HANDLE))
    with pytest.raises(OAuthCallbackError, match='can not be read') as error:
        await create_client().callback(params)

    assert error.value.params == params
