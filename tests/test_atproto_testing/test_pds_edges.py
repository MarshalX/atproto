"""Refusals and account changes of the in-memory PDS, as the reference implementation makes them."""

import typing as t

import pytest
from atproto_client import Client, models
from atproto_client.exceptions import RequestErrorBase
from atproto_testing import Account, Identities, MemoryPds, _repository, subscribe

from tests.test_atproto_testing.pds_helpers import POST, create_post, login, make_post

_Repos = models.ComAtprotoSyncSubscribeRepos
_KIND: t.Final = 'com.atproto.repo.applyWrites'
_CID: t.Final = 'bafyreie5cvv4h45feadgeuwhbcutmh6t2ceseocckahdoe6uat64zmz454'
_RKEY: t.Final = '3kaaaaaaaaa22'
_LIKE: t.Final = 'app.bsky.feed.like'

Refusal = t.Tuple[int, str, str]


@pytest.fixture
def pds() -> MemoryPds:
    return MemoryPds()


@pytest.fixture
def alice(pds: MemoryPds) -> Account:
    return pds.create_account('alice.test')


@pytest.fixture
def client(pds: MemoryPds, alice: Account) -> Client:
    return login(pds, alice)


def _refuse(function: t.Callable[..., object], *args: t.Any, **kwargs: t.Any) -> Refusal:
    with pytest.raises(RequestErrorBase) as raised:
        function(*args, **kwargs)

    response = raised.value.response
    assert response is not None
    content: t.Any = response.content
    return response.status_code, content.error, content.message


async def _read_events(pds: MemoryPds, cursor: int) -> t.List[t.Any]:
    """Get the events after the cursor. The last one is the creation of another account."""
    pds.create_account('last.test')
    events: t.List[t.Any] = []
    stream = subscribe(pds.server, _Repos, {'cursor': cursor})
    async for event in stream:
        if getattr(event, 'handle', None) == 'last.test':
            break

        events.append(event)

    await stream.aclose()
    return events


def _describe(event: t.Any) -> t.Tuple[t.Any, ...]:
    if isinstance(event, _Repos.Account):
        return 'account', event.active, event.status

    return event.py_type.partition('#')[2], getattr(event, 'handle', None)


def test_writes_that_do_not_fit(client: Client, alice: Account) -> None:
    failed = (500, 'InternalServerError', 'Internal Server Error')
    create_post(client, alice, 'First', rkey=_RKEY)
    head = client.com.atproto.sync.get_latest_commit({'did': alice.did}).cid

    def apply(count: int = 1, **write: t.Any) -> object:
        data: t.Any = {'repo': alice.did, 'writes': [{'collection': POST, **write}] * count}
        return client.com.atproto.repo.apply_writes(data)

    assert _refuse(create_post, client, alice, 'Second', rkey=_RKEY) == failed
    assert _refuse(apply, **{'$type': f'{_KIND}#update'}, rkey='a', value=make_post('a')) == failed
    assert _refuse(apply, **{'$type': f'{_KIND}#delete'}, rkey='a') == failed
    assert _refuse(apply, 201, **{'$type': f'{_KIND}#delete'}, rkey='a') == (
        400,
        'InvalidRequest',
        'Too many writes. Max: 200',
    )
    assert client.com.atproto.sync.get_latest_commit({'did': alice.did}).cid == head


def test_commit_is_compared_before_the_record(client: Client, alice: Account) -> None:
    created = create_post(client, alice, 'First', rkey=_RKEY)
    data: t.Any = {'repo': alice.did, 'collection': POST, 'rkey': _RKEY, 'swapRecord': _CID, 'swapCommit': _CID}
    refusal = (400, 'InvalidSwap', f'Commit was at {created.commit.cid}')

    assert _refuse(client.com.atproto.repo.put_record, {**data, 'record': make_post('Other')}) == refusal
    assert _refuse(client.com.atproto.repo.delete_record, data) == refusal

    unchanged = client.com.atproto.repo.put_record({**data, 'record': make_post('First')})
    assert (unchanged.cid, unchanged.commit) == (created.cid, None)


def test_like_that_replaces_itself(client: Client, alice: Account) -> None:
    post = create_post(client, alice, 'First')

    def like(created_at: str) -> t.Any:
        record = {'subject': {'uri': post.uri, 'cid': post.cid}, 'createdAt': created_at}
        data: t.Any = {'repo': alice.did, 'collection': _LIKE, 'rkey': _RKEY, 'record': record}
        return client.com.atproto.repo.create_record(data)

    first, second = like('2026-01-01T00:00:00Z'), like('2026-01-02T00:00:00Z')
    assert first.uri == second.uri
    assert client.com.atproto.repo.get_record({'repo': alice.did, 'collection': _LIKE, 'rkey': _RKEY}).cid == second.cid


def test_new_like_does_not_read_earlier_ones(client: Client, alice: Account, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: t.List[t.Any] = []
    get_unique_subject = _repository.get_unique_subject

    def spy(record: t.Dict[str, t.Any]) -> t.Optional[str]:
        calls.append(record)
        return get_unique_subject(record)

    monkeypatch.setattr(_repository, 'get_unique_subject', spy)
    post = create_post(client, alice, 'First')
    counts: t.List[int] = []
    for index in range(10):
        calls.clear()
        client.like(f'at://{alice.did}/{POST}/{index}', post.cid)
        counts.append(len(calls))

    assert len(set(counts)) == 1


def test_like_is_unique_after_every_kind_of_change(client: Client, alice: Account) -> None:
    first, second = (create_post(client, alice, text) for text in ('First', 'Second'))

    def write(method: str, rkey: str, post: t.Any) -> None:
        record = {'subject': {'uri': post.uri, 'cid': post.cid}, 'createdAt': '2026-01-01T00:00:00Z'}
        data = {'repo': alice.did, 'collection': _LIKE, 'rkey': rkey, 'record': record}
        getattr(client.com.atproto.repo, method)(data)

    def get_rkeys() -> t.List[str]:
        page = client.com.atproto.repo.list_records({'repo': alice.did, 'collection': _LIKE})
        return sorted(record.uri.rpartition('/')[2] for record in page.records)

    write('put_record', 'a', first)
    write('put_record', 'b', first)
    write('create_record', 'c', first)
    assert get_rkeys() == ['c']

    write('put_record', 'c', second)
    write('create_record', 'd', first)
    assert get_rkeys() == ['c', 'd']

    client.com.atproto.repo.delete_record({'repo': alice.did, 'collection': _LIKE, 'rkey': 'd'})
    write('create_record', 'e', first)
    write('create_record', 'f', second)
    assert get_rkeys() == ['e', 'f']


def test_deleting_one_of_two_equal_records(client: Client, alice: Account) -> None:
    first, second = (create_post(client, alice, 'Same', rkey=rkey) for rkey in ('a', 'b'))
    assert first.cid == second.cid

    client.com.atproto.repo.delete_record({'repo': alice.did, 'collection': POST, 'rkey': 'a'})
    found = client.com.atproto.repo.get_record({'repo': alice.did, 'collection': POST, 'rkey': 'b'})
    assert (found.cid, found.value['text']) == (second.cid, 'Same')
    assert client.com.atproto.sync.get_blocks({'did': alice.did, 'cids': [second.cid]})
    assert client.com.atproto.sync.get_repo({'did': alice.did, 'since': '2222222222222'})


def test_unknown_repositories(client: Client) -> None:
    get_record, list_records = client.com.atproto.repo.get_record, client.com.atproto.repo.list_records

    assert _refuse(get_record, {'repo': 'bob.test', 'collection': POST, 'rkey': 'a'}) == (
        400,
        'InvalidRequest',
        'Could not locate record',
    )
    assert _refuse(list_records, {'repo': 'bob.test', 'collection': POST}) == (
        400,
        'InvalidRequest',
        'Could not find repo: bob.test',
    )
    assert _refuse(client.com.atproto.repo.describe_repo, {'repo': 'bob.test'})[1] == 'RepoNotFound'
    assert _refuse(client.resolve_handle, 'bob.test')[1:] == ('HandleNotFound', 'Unable to resolve handle')
    assert _refuse(client.resolve_handle, 'bob.example.com')[1:] == ('InvalidRequest', 'Unable to resolve handle')


@pytest.mark.parametrize(
    'query',
    [
        f'repo.listRecords?repo=alice.test&collection={POST}&limit=0',
        f'repo.listRecords?repo=alice.test&collection={POST}&limit=101',
        'sync.listRepos?limit=0',
        'sync.listRepos?limit=1001',
    ],
)
def test_limits_of_pages(client: Client, query: str) -> None:
    assert _refuse(client.request.get, f'http://pds/xrpc/com.atproto.{query}')[:2] == (400, 'InvalidRequest')


def test_cursors_of_repositories(pds: MemoryPds, client: Client, alice: Account) -> None:
    list_repos = client.com.atproto.sync.list_repos
    first = list_repos({'limit': 1, 'cursor': ''})
    assert first.cursor is not None
    assert first.cursor.endswith(f'::{alice.did}')

    for cursor in ('a', '1', '1::', '::a', 'x::did:plc:a', '1::a::b'):
        assert _refuse(list_repos, {'cursor': cursor}) == (400, 'InvalidRequest', 'Malformed cursor')

    bob = pds.create_account('bob.test')
    pds.delete_account(alice)
    assert [repo.did for repo in list_repos({'cursor': first.cursor}).repos] == [bob.did]


def test_blob_limit() -> None:
    pds = MemoryPds(blob_upload_limit=8)
    client = login(pds, pds.create_account('alice.test'))

    assert client.com.atproto.server.describe_server().blob_upload_limit == 8
    assert MemoryPds().client().com.atproto.server.describe_server().blob_upload_limit == 5 * 1024 * 1024
    assert client.upload_blob(bytes(8)).blob.size == 8
    assert _refuse(client.upload_blob, bytes(9))[:2] == (413, 'PayloadTooLarge')


@pytest.mark.parametrize(
    ('data', 'declared', 'expected'),
    [
        (b'text', 'text/Plain; charset=utf-8', 'text/Plain'),
        (b'text', '*/*', '*/*'),
        (b'\xff\xd8\xff\xe0', 'image/png', 'image/jpeg'),
        (b'GIF89a', 'text/plain', 'image/gif'),
        (b'RIFF\0\0\0\0WEBP', 'text/plain', 'image/webp'),
        (b'\0\0\0\x18ftypisom', 'text/plain', 'video/mp4'),
        (b'\0\0\0\x18ftypqt  ', 'text/plain', 'video/quicktime'),
    ],
)
def test_types_of_blobs(client: Client, data: bytes, declared: str, expected: str) -> None:
    assert client.upload_blob(data, declared).blob.mime_type == expected


def test_kinds_of_wrong_tokens(pds: MemoryPds, client: Client, alice: Account) -> None:
    invalid = (400, 'InvalidToken', 'Token could not be verified')
    pds.access_lifetime = -1
    expired = pds.client().com.atproto.server.create_session({'identifier': alice.did, 'password': alice.password})

    def get_session(value: str) -> Refusal:
        method = pds.client().com.atproto.server.get_session
        return _refuse(method, headers={'Authorization': value})

    assert get_session(f'Bearer {expired.access_jwt}') == (400, 'ExpiredToken', 'Token has expired')
    assert get_session(f'Bearer {expired.refresh_jwt}') == invalid
    assert get_session('Bearer a.b.c') == invalid
    assert get_session('Basic YTpi') == (400, 'InvalidToken', 'Unexpected authorization type')
    assert _refuse(pds.client().com.atproto.server.get_session)[:2] == (401, 'AuthMissing')
    assert _refuse(pds.client().com.atproto.server.refresh_session)[:2] == (401, 'AuthMissing')


@pytest.mark.parametrize(
    ('changes', 'refusal'),
    [
        ({'email': None}, (400, 'InvalidRequest', 'Email is required')),
        ({'email': 'bob@localhost'}, (400, 'InvalidRequest', 'This email address is not supported, please use a')),
        ({'email': 'Alice@example.com'}, (400, 'InvalidRequest', 'Email already taken: Alice@example.com')),
        ({'handle': 'Alice.test'}, (400, 'InvalidRequest', 'Handle already taken: alice.test')),
        ({'handle': 'bob.example.com'}, (400, 'UnsupportedDomain', 'Not a supported handle domain')),
        ({'handle': 'a.bob.test'}, (400, 'InvalidHandle', 'Invalid characters in handle')),
        ({'handle': 'bo.test'}, (400, 'InvalidHandle', 'Handle too short')),
        ({'handle': f'{"b" * 19}.test'}, (400, 'InvalidHandle', 'Handle too long')),
        ({'password': 'a' * 257}, (400, 'InvalidRequest', 'Password too long. Maximum length is 256')),
        ({'plcOp': {}}, (400, 'InvalidRequest', 'Unsupported input: "plcOp"')),
        ({'did': 'did:plc:a'}, (401, 'AuthenticationRequired', 'Missing auth to create account with did')),
    ],
)
def test_refused_accounts(pds: MemoryPds, changes: t.Dict[str, t.Any], refusal: Refusal) -> None:
    pds.create_account('alice.test', email='alice@example.com')
    data: t.Any = {'handle': 'bob.test', 'email': 'bob@example.com', 'password': 'secret', **changes}
    data = {name: value for name, value in data.items() if value is not None}
    status, error, message = _refuse(pds.client().com.atproto.server.create_account, data)

    assert (status, error) == refusal[:2]
    assert message.startswith(refusal[2])


def test_handle_of_another_pds() -> None:
    identities = Identities()
    first, second = MemoryPds(identities=identities), MemoryPds(identities=identities)
    alice = first.create_account('alice.test')
    bob = second.create_account('bob.test')

    data: t.Any = {'handle': 'alice.test', 'email': 'alice@example.com', 'password': 'secret'}
    taken = 'Handle already taken: alice.test'
    create_account = second.client().com.atproto.server.create_account
    assert _refuse(create_account, data) == (400, 'InvalidRequest', taken)

    update_handle = login(second, bob).com.atproto.identity.update_handle
    assert _refuse(update_handle, {'handle': 'alice.test'}) == (400, 'HandleNotAvailable', taken)
    with pytest.raises(ValueError, match=taken):
        second.create_account('alice.test')

    first.delete_account(alice)
    assert create_account(data).did != alice.did


@pytest.mark.asyncio
async def test_change_of_a_handle(pds: MemoryPds, client: Client, alice: Account) -> None:
    update_handle = client.com.atproto.identity.update_handle
    pds.create_account('bob.test')

    assert _refuse(update_handle, {'handle': 'bob.test'})[:2] == (400, 'HandleNotAvailable')
    assert _refuse(update_handle, {'handle': 'a.test'})[:2] == (400, 'InvalidHandle')
    assert _refuse(update_handle, {'handle': 'alice.example.com'})[2] == 'External handle did not resolve to DID'

    update_handle({'handle': 'Alicia.test'})
    pds.update_handle(alice, 'alicia.test')
    pds.update_handle(alice, 'alice.example.com')
    with pytest.raises(ValueError, match='already taken'):
        pds.update_handle(alice, 'bob.test')

    assert [_describe(event) for event in await _read_events(pds, 8)] == [
        ('identity', 'alicia.test'),
        ('identity', 'alicia.test'),
        ('identity', 'alice.example.com'),
    ]
    assert (alice.handle, alice.identity.did_doc.get_handle()) == ('alice.example.com', 'alice.example.com')
    assert client.resolve_handle('alice.example.com').did == alice.did
    assert _refuse(client.resolve_handle, 'alice.test')[1] == 'HandleNotFound'
    assert pds.create_account('alice.test').did != alice.did


@pytest.mark.asyncio
async def test_deactivated_account(pds: MemoryPds, client: Client, alice: Account) -> None:
    post = create_post(client, alice, 'First')
    others, did = pds.client(), {'did': alice.did}
    client.com.atproto.server.deactivate_account({})

    session = client.com.atproto.server.get_session()
    assert (session.active, session.status) == (False, 'deactivated')
    assert _refuse(create_post, client, alice, 'Second')[:2] == (401, 'AccountDeactivated')
    assert _refuse(others.com.atproto.sync.get_repo, did)[:2] == (400, 'RepoDeactivated')
    assert _refuse(others.com.atproto.repo.describe_repo, {'repo': alice.did})[1] == 'RepoDeactivated'
    assert _refuse(others.resolve_handle, alice.handle)[1] == 'HandleNotFound'
    rkey = post.uri.rpartition('/')[2]
    assert _refuse(others.app.bsky.feed.post.get, alice.did, rkey)[2] == 'Could not locate record'
    assert client.com.atproto.sync.get_repo(did)

    status = others.com.atproto.sync.get_repo_status(did)
    (listed,) = others.com.atproto.sync.list_repos().repos
    assert (status.active, status.status, status.rev) == (False, 'deactivated', None)
    assert (listed.active, listed.status) == (False, 'deactivated')

    credentials: t.Any = {'identifier': alice.did, 'password': alice.password}
    assert others.com.atproto.server.create_session(credentials).status == 'deactivated'
    assert _refuse(others.get_profile, alice.did) == (400, 'AccountDeactivated', 'Account is deactivated')

    client.com.atproto.server.activate_account()
    assert create_post(client, alice, 'Second')
    events = await _read_events(pds, 5)
    assert [_describe(event) for event in events[:-1]] == [
        ('account', False, 'deactivated'),
        ('account', True, None),
        ('identity', 'alice.test'),
        ('sync', None),
    ]
    assert events[-1].since == events[-2].rev


@pytest.mark.asyncio
async def test_account_that_was_taken_down(pds: MemoryPds, client: Client, alice: Account) -> None:
    pds.set_status(alice, 'takendown')
    credentials: t.Any = {'identifier': alice.did, 'password': alice.password}

    assert _refuse(create_post, client, alice, 'First')[:2] == (401, 'AccountTakedown')
    assert _refuse(client.upload_blob, b'text')[:2] == (401, 'AccountTakedown')
    assert _refuse(client.com.atproto.server.get_session)[2] == f'Could not find user info for account: {alice.did}'
    assert _refuse(client.com.atproto.server.activate_account)[1] == 'AccountNotFound'
    assert _refuse(pds.client().com.atproto.server.create_session, credentials)[:2] == (401, 'AccountTakedown')
    assert _refuse(pds.client().com.atproto.sync.get_latest_commit, {'did': alice.did})[1] == 'RepoTakendown'

    pds.set_status(alice, None)
    assert create_post(client, alice, 'First')
    assert [_describe(event) for event in await _read_events(pds, 4)] == [
        ('account', False, 'takendown'),
        ('account', True, None),
        ('commit', None),
    ]


@pytest.mark.asyncio
async def test_deleted_account(pds: MemoryPds, client: Client, alice: Account) -> None:
    pds.delete_account(alice)

    assert _refuse(create_post, client, alice, 'First')[:2] == (403, 'AccountNotFound')
    assert _refuse(client.com.atproto.server.get_session)[2].startswith('Could not find user info')
    assert _refuse(pds.client().com.atproto.sync.get_repo_status, {'did': alice.did})[1] == 'RepoNotFound'
    assert pds.create_account('alice.test').did != alice.did
    assert _describe((await _read_events(pds, 4))[0]) == ('account', False, 'deleted')
