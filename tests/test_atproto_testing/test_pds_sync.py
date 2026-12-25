"""What other services read from the in-memory PDS."""

import socket
import threading
import typing as t
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from atproto_client import Client, models
from atproto_client.exceptions import BadRequestError, RequestErrorBase
from atproto_core.car import CAR
from atproto_core.cid import CID
from atproto_crypto.did import private_key_to_did_key
from atproto_identity.cache.in_memory_cache import DidInMemoryCache
from atproto_identity.did.resolvers.plc_resolver import DidPlcResolver
from atproto_identity.resolver import IdResolver
from atproto_indexer import Indexer, VerifiedFirehose
from atproto_repo import verify_commit, verify_record_proof, verify_sync
from atproto_repo.sync import RepoTracker
from atproto_server import XrpcServer
from atproto_server.auth import ServiceAuth, ServiceCredentials
from atproto_testing import Account, MemoryPds, subscribe, test_client

from tests.test_atproto_testing.pds_helpers import POST, create_post, login, make_post

_Repos = models.ComAtprotoSyncSubscribeRepos
_TIMEOUT: t.Final = 60.0
_OTHER_CID: t.Final = 'bafyreie5cvv4h45feadgeuwhbcutmh6t2ceseocckahdoe6uat64zmz454'


@pytest.fixture
def pds() -> MemoryPds:
    return MemoryPds()


@pytest.fixture
def alice(pds: MemoryPds) -> Account:
    return pds.create_account('alice.test')


@pytest.fixture
def client(pds: MemoryPds, alice: Account) -> Client:
    return login(pds, alice)


async def _read_events(pds: MemoryPds, count: int, cursor: int = 0) -> t.List[t.Any]:
    events: t.List[t.Any] = []
    stream = subscribe(pds.server, _Repos, {'cursor': cursor})
    async for event in stream:
        events.append(event)
        if len(events) == count:
            break

    await stream.aclose()
    return events


@pytest.mark.asyncio
async def test_events_prove_each_other(pds: MemoryPds, alice: Account, client: Client) -> None:
    created = create_post(client, alice, 'Hello')
    client.app.bsky.feed.post.delete(alice.did, created.uri.rpartition('/')[2])

    identity, account, first, sync, create, delete = await _read_events(pds, 6)
    assert [event.seq for event in (identity, account, first, sync, create, delete)] == [1, 2, 3, 4, 5, 6]
    assert (identity.handle, account.active) == ('alice.test', True)
    assert (first.since, first.prev_data, first.ops) == (None, None, [])
    assert str(create.commit) == created.commit.cid

    key = private_key_to_did_key(alice.identity.signing_key)
    data = verify_sync(sync, key).commit.data
    for event, action in ((create, 'create'), (delete, 'delete')):
        assert event.prev_data == data
        verified = verify_commit(event, key)
        data = verified.commit.data
        assert [op.action for op in event.ops] == [action]


#: Operations of the commit by presence of the record and two writes.
_PAIRS: t.Final[t.Dict[t.Tuple[bool, str, str], t.List[str]]] = {
    (False, 'create', 'update'): ['create'],
    (False, 'create', 'delete'): [],
    (True, 'update', 'update'): ['update'],
    (True, 'update', 'delete'): ['delete'],
    (True, 'delete', 'create'): ['update'],
}


@pytest.mark.parametrize('is_present', [False, True])
@pytest.mark.parametrize('second', ['create', 'update', 'delete'])
@pytest.mark.parametrize('first', ['create', 'update', 'delete'])
@pytest.mark.asyncio
async def test_two_writes_to_one_record(
    pds: MemoryPds, alice: Account, client: Client, first: str, second: str, is_present: bool
) -> None:
    kind = 'com.atproto.repo.applyWrites'
    texts = ['old'] if is_present else []
    for text in texts:
        create_post(client, alice, text, rkey='a')

    writes: t.List[t.Dict[str, t.Any]] = [
        {'$type': f'{kind}#{name}', 'collection': POST, 'rkey': 'a', 'value': make_post(text)}
        for name, text in ((first, 'first'), (second, 'second'))
    ]
    data: t.Any = {'repo': alice.did, 'writes': writes}

    def read() -> t.List[str]:
        return [record.text for record in client.app.bsky.feed.post.list(alice.did).records.values()]

    actions = _PAIRS.get((is_present, first, second))
    if actions is None:
        with pytest.raises(RequestErrorBase) as error:
            client.com.atproto.repo.apply_writes(data)

        assert error.value.response is not None
        assert error.value.response.status_code == 500
        assert read() == texts
        return

    results = client.com.atproto.repo.apply_writes(data).results
    assert [result.py_type for result in results or []] == [f'{kind}#{first}Result', f'{kind}#{second}Result']
    assert read() == ([] if second == 'delete' else ['second'])

    event = (await _read_events(pds, 5 + len(texts)))[-1]
    verify_commit(event, private_key_to_did_key(alice.identity.signing_key))
    assert [op.action for op in event.ops] == actions


@pytest.mark.asyncio
async def test_failed_write_sends_nothing(pds: MemoryPds, alice: Account, client: Client) -> None:
    with pytest.raises(BadRequestError):
        create_post(client, alice, 'Hello', swapCommit=_OTHER_CID)

    created = create_post(client, alice, 'Hello')
    (event,) = await _read_events(pds, 1, cursor=4)
    assert str(event.commit) == created.commit.cid


def test_parallel_writes(pds: MemoryPds, alice: Account) -> None:
    clients = [login(pds, alice) for _ in range(4)]

    def write(client: Client) -> t.List[str]:
        return [create_post(client, alice, 'Hello').uri for _ in range(10)]

    with ThreadPoolExecutor(len(clients)) as pool:
        uris = [uri for made in pool.map(write, clients) for uri in made]

    records = clients[0].com.atproto.repo.list_records({'repo': alice.did, 'collection': POST, 'limit': 100}).records
    assert {record.uri for record in records} == set(uris)
    assert len(uris) == 40


def test_export(alice: Account, client: Client) -> None:
    kept = create_post(client, alice, 'Kept')
    updated = create_post(client, alice, 'Before')
    data: t.Any = {'repo': alice.did, 'collection': POST, 'rkey': updated.uri.rpartition('/')[2]}
    head = client.com.atproto.repo.put_record({**data, 'record': make_post('After')})
    assert head.commit is not None

    full = CAR.from_bytes(client.com.atproto.sync.get_repo({'did': alice.did}))
    assert str(full.root) == head.commit.cid
    assert {CID.decode(kept.cid), CID.decode(head.cid)} <= full.blocks.keys()
    assert CID.decode(updated.cid) not in full.blocks

    changes = CAR.from_bytes(client.com.atproto.sync.get_repo({'did': alice.did, 'since': updated.commit.rev}))
    assert changes.root == full.root
    assert CID.decode(head.cid) in changes.blocks
    assert CID.decode(kept.cid) not in changes.blocks


def test_proofs_and_blocks(alice: Account, client: Client) -> None:
    created = create_post(client, alice, 'Hello')
    key = private_key_to_did_key(alice.identity.signing_key)

    def prove(rkey: str) -> t.Optional[t.Dict[str, t.Any]]:
        car = client.com.atproto.sync.get_record({'did': alice.did, 'collection': POST, 'rkey': rkey})
        return verify_record_proof(car, alice.did, key, POST, rkey).value

    assert prove(created.uri.rpartition('/')[2]) == make_post('Hello')
    assert prove('missing') is None

    blocks = CAR.from_bytes(client.com.atproto.sync.get_blocks({'did': alice.did, 'cids': [created.cid]})).blocks
    assert blocks == {CID.decode(created.cid): make_post('Hello')}
    with pytest.raises(BadRequestError, match='Could not find cids'):
        client.com.atproto.sync.get_blocks({'did': alice.did, 'cids': [_OTHER_CID]})


def test_repositories(pds: MemoryPds, alice: Account) -> None:
    others = [pds.create_account(handle) for handle in ('bob.test', 'carol.test')]
    client = pds.client()

    first = client.com.atproto.sync.list_repos({'limit': 2})
    assert [repo.did for repo in first.repos] == [alice.did, others[0].did]
    rest = client.com.atproto.sync.list_repos({'cursor': first.cursor})
    assert [repo.did for repo in rest.repos] == [others[1].did]
    assert client.com.atproto.sync.list_repos({'cursor': rest.cursor}).cursor is None

    latest = client.com.atproto.sync.get_latest_commit({'did': alice.did})
    assert (first.repos[0].head, first.repos[0].rev) == (latest.cid, latest.rev)
    assert client.com.atproto.sync.get_repo_status({'did': alice.did}).rev == latest.rev
    with pytest.raises(BadRequestError, match='RepoNotFound'):
        client.com.atproto.sync.get_latest_commit({'did': 'did:plc:aaaaaaaaaaaaaaaaaaaaaaaa'})


def test_accounts_call_other_servers(pds: MemoryPds, alice: Account) -> None:
    server: XrpcServer[ServiceCredentials] = XrpcServer(prefix_auth=ServiceAuth('did:web:feed.test'))
    callers: t.List[str] = []

    @server.query(models.ComAtprotoServerGetSession)
    def get_session(ctx: t.Any) -> models.ComAtprotoServerGetSession.Response:
        callers.append(ctx.auth.did)
        return models.ComAtprotoServerGetSession.Response(did=alice.did, handle=alice.handle)

    test_client(server, as_=alice.identity).com.atproto.server.get_session()
    assert callers == [alice.did]


def test_real_socket(pds: MemoryPds, alice: Account) -> None:
    with pds.serve() as url:
        assert pds.url == url
        client = Client(url)
        client.login(alice.handle, alice.password)
        assert client._base_url == f'{url}/xrpc'
        post = client.send_post('Hello')
        found = httpx.get(f'{url}/xrpc/com.atproto.repo.getRecord', params=_get_params(post.uri))
        assert found.json()['uri'] == post.uri

        bob = pds.create_account('bob.test')
        directory = DidPlcResolver(pds.plc_url)
        document = directory.ensure_resolve(bob.did)
        assert (document.get_handle(), document.get_pds_endpoint()) == ('bob.test', url)
        assert directory.resolve('did:plc:aaaaaaaaaaaaaaaaaaaaaaaa') is None

    assert pds.url == 'https://pds.test'
    assert alice.identity.did_doc.get_pds_endpoint() == 'https://pds.test'


def _has_ipv6() -> bool:
    try:
        socket.create_server(('::1', 0), family=socket.AF_INET6).close()
    except OSError:
        return False

    return True


@pytest.mark.skipif(not _has_ipv6(), reason='needs IPv6')
def test_real_socket_with_ipv6(pds: MemoryPds, alice: Account) -> None:
    with pds.serve('::1') as url:
        assert url.startswith('http://[::1]:')
        client = Client(url)
        client.login(alice.handle, alice.password)
        assert client.send_post('Hello').uri.startswith(f'at://{alice.did}/')


def _get_params(uri: str) -> t.Dict[str, str]:
    repo, collection, rkey = uri[len('at://') :].split('/')
    return {'repo': repo, 'collection': collection, 'rkey': rkey}


def test_verified_firehose_follows_it(pds: MemoryPds, alice: Account) -> None:
    seen: t.List[t.Tuple[str, str]] = []
    finished_accounts = threading.Semaphore(0)

    with pds.serve() as url:
        tracker = RepoTracker(
            resolver=IdResolver(plc_url=pds.plc_url, cache=DidInMemoryCache()), policy='strict', allow_http=True
        )
        source = VerifiedFirehose(tracker=tracker, base_uri=f'{url.replace("http", "ws", 1)}/xrpc', start=0)
        indexer = Indexer(source)

        @indexer.on(POST)
        def save_post(event: t.Any) -> None:
            seen.append((event.action, event.uri))
            if event.uri.endswith('/last'):
                finished_accounts.release()

        @indexer.on_delete(POST)
        def drop_post(event: t.Any) -> None:
            seen.append(('delete', event.uri))

        thread = threading.Thread(target=indexer.run, daemon=True)
        thread.start()
        try:
            uris = _make_history(Client(url), alice)
            bob = pds.create_account('bob.test')
            create_post(login(pds, bob), bob, 'Hello', rkey='last')
            create_post(login(pds, alice), alice, 'Hello', rkey='last')
            # only the events of one account come in order
            assert all(finished_accounts.acquire(timeout=_TIMEOUT) for _ in range(2))
        finally:
            indexer.stop()
            thread.join(_TIMEOUT)

    assert [item for item in seen if item[1] in uris] == [
        *(('create', uri) for uri in uris),
        ('update', uris[0]),
        *(('delete', uri) for uri in uris[1:]),
    ]
    stats = tracker.stats
    assert (stats.desynchronized, stats.rejected, stats.queued, stats.unverified) == (0, 0, 0, 0)


def _make_history(client: Client, account: Account) -> t.List[str]:
    client.login(account.handle, account.password)
    uris = [create_post(client, account, f'Post {number}').uri for number in range(20)]
    data: t.Any = {**_get_params(uris[0]), 'record': make_post('Changed')}
    client.com.atproto.repo.put_record(data)
    for uri in uris[1:]:
        client.delete_post(uri)

    return uris
