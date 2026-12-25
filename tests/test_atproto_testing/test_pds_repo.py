"""Sessions, records and blobs of the in-memory PDS, method by method."""

import hashlib
import time
import typing as t

import pytest
from atproto_client import Client, Session, models
from atproto_client.exceptions import BadRequestError, RequestErrorBase, UnauthorizedError
from atproto_core.cbor import encode_dag
from atproto_core.cid import CID
from atproto_lexicon.parser import lexicon_parse
from atproto_testing import Account, MemoryPds, sessions

from tests.test_atproto_testing.pds_helpers import POST, create_post, login, make_post

_NOTE: t.Final = 'com.example.note'
_NOTE_LEXICON: t.Final = {
    'lexicon': 1,
    'id': _NOTE,
    'defs': {
        'main': {
            'type': 'record',
            'key': 'tid',
            'record': {'type': 'object', 'required': ['text'], 'properties': {'text': {'type': 'string'}}},
        }
    },
}
_GRACE: t.Final = 2 * 60 * 60
_RKEY: t.Final = '3kaaaaaaaaa22'


@pytest.fixture
def pds() -> MemoryPds:
    return MemoryPds()


@pytest.fixture
def alice(pds: MemoryPds) -> Account:
    return pds.create_account('alice.test')


@pytest.fixture
def client(pds: MemoryPds, alice: Account) -> Client:
    return login(pds, alice)


def _refresh(client: Client, token: str) -> models.ComAtprotoServerRefreshSession.Response:
    headers = {'Authorization': f'Bearer {token}'}
    return client.com.atproto.server.refresh_session(headers=headers, ignore_session_check=True)


def _get_session(client: Client, token: str) -> models.ComAtprotoServerGetSession.Response:
    headers = {'Authorization': f'Bearer {token}'}
    return client.com.atproto.server.get_session(headers=headers, ignore_session_check=True)


def _get_tokens(client: Client) -> Session:
    session = client._session
    assert session is not None
    return session


def test_rotation_of_refresh_tokens(pds: MemoryPds, client: Client) -> None:
    old = _get_tokens(client).copy()
    first, second = _refresh(client, old.refresh_jwt), _refresh(client, old.refresh_jwt)

    assert len({old.refresh_jwt, first.refresh_jwt, second.refresh_jwt}) == 3
    client.com.atproto.server.delete_session(
        headers={'Authorization': f'Bearer {first.refresh_jwt}'}, ignore_session_check=True
    )
    with pytest.raises(BadRequestError, match='ExpiredToken: Token has been revoked'):
        _refresh(client, second.refresh_jwt)

    assert _get_session(client, first.access_jwt).active


def test_old_refresh_token_works_for_two_hours(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    started_at = time.time()
    now = started_at
    monkeypatch.setattr(sessions.time, 'time', lambda: now)
    old = _get_tokens(client).refresh_jwt
    new = _refresh(client, old).refresh_jwt

    now = started_at + _GRACE - 1
    _refresh(client, old)
    now = started_at + _GRACE
    with pytest.raises(BadRequestError, match='ExpiredToken: Token has been revoked'):
        _refresh(client, old)

    _refresh(client, new)


def test_takedown_revokes_refresh_tokens(pds: MemoryPds, alice: Account, client: Client) -> None:
    other = _get_tokens(login(pds, pds.create_account('bob.test')))
    pds.set_status(alice, 'takendown')
    pds.set_status(alice, None)

    with pytest.raises(BadRequestError, match='ExpiredToken: Token has been revoked'):
        _refresh(client, _get_tokens(client).refresh_jwt)
    _refresh(client, other.refresh_jwt)


def test_deletion_ends_the_sessions(pds: MemoryPds, alice: Account, client: Client) -> None:
    tokens = _get_tokens(client)
    pds.delete_account(alice)
    pds.create_account(alice.handle)

    for call, token in ((_refresh, tokens.refresh_jwt), (_get_session, tokens.access_jwt)):
        with pytest.raises(BadRequestError, match='Could not find user info for account'):
            call(client, token)


def test_expired_tokens(pds: MemoryPds, alice: Account) -> None:
    client = pds.client()
    pds.access_lifetime = pds.refresh_lifetime = -1
    session = client.com.atproto.server.create_session({'identifier': alice.did, 'password': alice.password})

    with pytest.raises(BadRequestError, match='ExpiredToken'):
        _get_session(client, session.access_jwt)
    with pytest.raises(BadRequestError, match='ExpiredToken'):
        _refresh(client, session.refresh_jwt)

    headers = {'Authorization': f'Bearer {session.refresh_jwt}'}
    client.com.atproto.server.delete_session(headers=headers)


def test_wrong_tokens(client: Client) -> None:
    tokens = _get_tokens(client)
    for token in ('nonsense', tokens.access_jwt[:-4], tokens.refresh_jwt):
        with pytest.raises(BadRequestError, match='InvalidToken'):
            _get_session(client, token)
    with pytest.raises(BadRequestError, match='InvalidToken'):
        _refresh(client, tokens.access_jwt)


def test_accounts(pds: MemoryPds, alice: Account) -> None:
    client = pds.client()
    data = {'handle': 'Bob.test', 'password': 'secret', 'email': 'bob@example.com'}
    bob = client.com.atproto.server.create_account(t.cast('models.ComAtprotoServerCreateAccount.DataDict', data))

    assert bob.handle == 'bob.test'
    assert _get_session(client, bob.access_jwt).email == 'bob@example.com'
    assert client.login('BOB@example.com', 'secret')
    with pytest.raises(ValueError, match='already taken'):
        pds.create_account('ALICE.test')
    with pytest.raises(ValueError, match='is not a handle'):
        pds.create_account('alice')


def test_only_the_owner_writes(pds: MemoryPds, alice: Account, client: Client) -> None:
    bob = pds.create_account('bob.test')

    with pytest.raises(UnauthorizedError):
        create_post(client, bob, 'Hello')
    with pytest.raises(UnauthorizedError, match='AuthMissing'):
        create_post(pds.client(), alice, 'Hello')
    with pytest.raises(RequestErrorBase, match='AccountNotFound'):
        client.com.atproto.repo.create_record({'repo': 'carol.test', 'collection': POST, 'record': make_post('Hello')})


def test_creating_records(alice: Account, client: Client) -> None:
    created = create_post(client, alice, 'Hello')
    assert created.validation_status == 'valid'
    # equal if the clock did not tick in between, as on Windows
    assert created.commit.rev >= created.uri.rpartition('/')[2]

    assert client.com.atproto.sync.get_latest_commit({'did': alice.did}).cid == created.commit.cid


def test_record_is_kept_as_it_was_sent(alice: Account, client: Client) -> None:
    link = 'bafyreie5cvv4h45feadgeuwhbcutmh6t2ceseocckahdoe6uat64zmz454'
    record = {
        '$type': _NOTE,
        'link': {'$link': link},
        'data': {'$bytes': 'YWJj'},
        'nothing': None,
        'nested': {'list': [None, 1, {'$link': link}]},
    }
    created = client.com.atproto.repo.create_record({'repo': alice.did, 'collection': _NOTE, 'record': record})
    params = {'repo': alice.did, 'collection': _NOTE, 'rkey': created.uri.rpartition('/')[2]}
    response = client.request.get('http://t/xrpc/com.atproto.repo.getRecord', params=params)

    assert t.cast('t.Any', response.content)['value'] == record
    stored = {
        '$type': _NOTE,
        'link': CID.decode(link),
        'data': b'abc',
        'nothing': None,
        'nested': {'list': [None, 1, CID.decode(link)]},
    }
    digest = hashlib.sha256(encode_dag(stored)).digest()
    assert created.cid == str(CID(b'\x01\x71\x12\x20' + digest))


def test_validation(pds: MemoryPds, alice: Account, client: Client) -> None:
    def create(record: t.Dict[str, t.Any], collection: str = POST, **kwargs: t.Any) -> t.Any:
        data: t.Any = {'repo': alice.did, 'collection': collection, 'record': record, **kwargs}
        return client.com.atproto.repo.create_record(data)

    invalid = {**make_post('Hello'), 'text': 1}
    with pytest.raises(BadRequestError, match=r'Invalid app\.bsky\.feed\.post record: record/text'):
        create(invalid)
    assert create(invalid, validate=False).validation_status is None

    assert create({'text': 1}, _NOTE).validation_status == 'unknown'
    with pytest.raises(BadRequestError, match='Unknown lexicon type'):
        create({'text': 1}, _NOTE, validate=True)
    with pytest.raises(BadRequestError, match=r'Invalid \$type: expected com\.example\.note, got app\.bsky'):
        create(make_post('Hello'), _NOTE)
    with pytest.raises(BadRequestError, match='float'):
        create({'number': 1.5}, _NOTE)


def test_validation_with_lexicons() -> None:
    pds = MemoryPds(lexicons=[lexicon_parse(t.cast('t.Dict[str, t.Any]', _NOTE_LEXICON))])
    alice = pds.create_account('alice.test')
    client = login(pds, alice)

    def create(record: t.Dict[str, t.Any], **kwargs: t.Any) -> t.Any:
        data: t.Any = {'repo': alice.did, 'collection': _NOTE, 'record': record, **kwargs}
        return client.com.atproto.repo.create_record(data)

    assert create({'text': 'a'}, validate=True).validation_status == 'valid'
    with pytest.raises(BadRequestError, match=r'Invalid com\.example\.note record: record/text'):
        create({'text': 1})
    with pytest.raises(BadRequestError, match='rkey'):
        create({'text': 'a'}, rkey='self')


def test_putting_records(alice: Account, client: Client) -> None:
    def put(text: str, **kwargs: t.Any) -> t.Any:
        data: t.Any = {'repo': alice.did, 'collection': POST, 'rkey': _RKEY, 'record': make_post(text), **kwargs}
        return client.com.atproto.repo.put_record(data)

    with pytest.raises(BadRequestError, match='InvalidSwap: Record was at null'):
        put('First', swapRecord=str(CID.decode('bafyreie5cvv4h45feadgeuwhbcutmh6t2ceseocckahdoe6uat64zmz454')))

    first = put('First')
    assert put('First').commit is None

    second = put('Second', swapRecord=first.cid)
    assert second.uri == first.uri
    assert second.cid != first.cid
    with pytest.raises(BadRequestError, match=f'InvalidSwap: Record was at {second.cid}'):
        put('Third', swapRecord=first.cid)
    with pytest.raises(BadRequestError, match='Invalid CID'):
        put('Third', swapRecord='bafyrei')

    assert client.app.bsky.feed.post.get(alice.did, _RKEY).cid == second.cid


def test_put_that_expects_no_record(alice: Account, client: Client) -> None:
    session = _get_tokens(client)
    body = {'repo': alice.did, 'collection': POST, 'rkey': _RKEY, 'swapRecord': None}

    def put(text: str) -> t.Any:
        return client.request.post(
            'http://t/xrpc/com.atproto.repo.putRecord',
            json={**body, 'record': make_post(text)},
            headers={'Authorization': f'Bearer {session.access_jwt}'},
        )

    assert put('First').success
    with pytest.raises(BadRequestError, match='InvalidSwap'):
        put('Second')


def test_deleting_records(alice: Account, client: Client) -> None:
    created = create_post(client, alice, 'Hello', rkey=_RKEY)
    other = create_post(client, alice, 'Other')

    def delete(**kwargs: str) -> models.ComAtprotoRepoDeleteRecord.Response:
        data: t.Any = {'repo': alice.did, 'collection': POST, 'rkey': _RKEY, **kwargs}
        return client.com.atproto.repo.delete_record(data)

    with pytest.raises(BadRequestError, match='InvalidSwap'):
        delete(swapRecord=other.cid)
    deleted = delete(swapRecord=created.cid, swapCommit=other.commit.cid)

    assert deleted.commit is not None
    assert delete().commit is None
    with pytest.raises(BadRequestError, match='RecordNotFound'):
        client.com.atproto.repo.get_record({'repo': alice.did, 'collection': POST, 'rkey': _RKEY})


def test_swap_of_a_commit(alice: Account, client: Client) -> None:
    first = create_post(client, alice, 'First')
    second = create_post(client, alice, 'Second', swapCommit=first.commit.cid)

    with pytest.raises(BadRequestError, match=f'InvalidSwap: Commit was at {second.commit.cid}'):
        create_post(client, alice, 'Third', swapCommit=first.commit.cid)
    assert len(client.app.bsky.feed.post.list(alice.did).records) == 2


def test_applying_writes(alice: Account, client: Client) -> None:
    kind = 'com.atproto.repo.applyWrites'

    def apply(*writes: t.Dict[str, t.Any]) -> t.Any:
        data: t.Any = {'repo': alice.did, 'writes': [{'collection': POST, **write} for write in writes]}
        return client.com.atproto.repo.apply_writes(data)

    created = apply(
        {'$type': f'{kind}#create', 'rkey': _RKEY, 'value': make_post('First')},
        {'$type': f'{kind}#create', 'value': make_post('Second')},
    )
    assert [result.validation_status for result in created.results] == ['valid', 'valid']

    changed = apply(
        {'$type': f'{kind}#update', 'rkey': _RKEY, 'value': make_post('Changed')},
        {'$type': f'{kind}#delete', 'rkey': created.results[1].uri.rpartition('/')[2]},
    )
    assert [result.py_type for result in changed.results] == [f'{kind}#updateResult', f'{kind}#deleteResult']
    records = client.app.bsky.feed.post.list(alice.did).records
    assert [record.text for record in records.values()] == ['Changed']


def test_pages_of_records(alice: Account, client: Client) -> None:
    for text in ('a', 'b', 'c'):
        create_post(client, alice, text, rkey=text)

    def read(**params: t.Any) -> t.Tuple[t.List[str], t.Optional[str]]:
        params = {'repo': 'alice.test', 'collection': POST, **params}
        page = client.com.atproto.repo.list_records(t.cast('models.ComAtprotoRepoListRecords.ParamsDict', params))
        return [t.cast('t.Any', record.value).text for record in page.records], page.cursor

    assert read() == (['c', 'b', 'a'], 'a')
    assert read(limit=2) == (['c', 'b'], 'b')
    assert read(limit=2, cursor='b') == (['a'], 'a')
    assert read(cursor='a') == ([], None)
    assert read(limit=2, reverse=True) == (['a', 'b'], 'b')
    assert read(cursor='b', reverse=True) == (['c'], 'c')
    with pytest.raises(BadRequestError, match='Could not find repo'):
        client.com.atproto.repo.list_records({'repo': 'bob.test', 'collection': POST})


def test_blobs(alice: Account, client: Client) -> None:
    def create(blob: t.Dict[str, t.Any], rkey: str) -> t.Any:
        data: t.Any = {'repo': alice.did, 'collection': _NOTE, 'rkey': rkey, 'record': {'file': blob}}
        return client.com.atproto.repo.create_record(data)

    def download(cid: str) -> bytes:
        return client.com.atproto.sync.get_blob({'did': alice.did, 'cid': cid})

    blob = client.upload_blob(b'text', 'text/plain; charset=utf-8').blob
    cid = str(blob.cid)
    ref: t.Dict[str, t.Any] = {'$type': 'blob', 'ref': {'$link': cid}, 'mimeType': 'text/plain', 'size': 4}
    assert (blob.mime_type, blob.size) == ('text/plain', 4)
    with pytest.raises(BadRequestError, match='BlobNotFound'):
        download(cid)

    with pytest.raises(BadRequestError, match='InvalidMimeType'):
        create({**ref, 'mimeType': 'image/png'}, 'a')
    with pytest.raises(BadRequestError, match='InvalidSize'):
        create({**ref, 'size': 5}, 'a')
    with pytest.raises(BadRequestError, match='BlobNotFound'):
        create({**ref, 'ref': {'$link': 'bafkreihdwdcefgh4dqkjv67uzcmw7ojee6xedzdetojuzjevtenxquvyku'}}, 'a')
    with pytest.raises(BadRequestError, match='Legacy blobs'):
        create({'cid': cid, 'mimeType': 'text/plain'}, 'a')

    for rkey in ('a', 'b'):
        create(ref, rkey)
    client.com.atproto.repo.delete_record({'repo': alice.did, 'collection': _NOTE, 'rkey': 'a'})
    assert download(cid) == b'text'

    client.com.atproto.repo.delete_record({'repo': alice.did, 'collection': _NOTE, 'rkey': 'b'})
    with pytest.raises(BadRequestError, match='BlobNotFound'):
        download(cid)
