import typing as t

import libipld
import pytest
from atproto_client import models
from atproto_core.cid import CID
from atproto_repo import CreateRecord, RepoWriter, _blocks
from atproto_repo._blocks import block_cid, read_car
from atproto_repo.exceptions import CommitVerificationError, MissingBlockError
from atproto_repo.sync import RecordEvent, _fetch
from atproto_repo.sync._changes import RepoEvents, advance, compare
from atproto_repo.sync._fetch import _read_snapshot
from atproto_repo.verify import verify_commit

from .repo_builder import COLLECTION, DID, PRIVATE_KEY, SIGNING_KEY, add_block, commit_event, entry, post, signed_car

_BLOCK = {'a': 1}
_CID = block_cid(_BLOCK)
_CAR = libipld.encode_car([_CID], {_CID: _BLOCK})
_HEADER = {'roots': [_CID], 'version': 1}


def _section(data: bytes) -> bytes:
    size = len(data)
    prefix = b''
    while size >= 0x80:
        prefix += bytes([size & 0x7F | 0x80])
        size >>= 7

    return prefix + bytes([size]) + data


def _car(*blocks: bytes, header: t.Any = _HEADER) -> bytes:
    return _section(libipld.encode_dag_cbor(header)) + b''.join(map(_section, blocks))


def test_blocks_of_a_file() -> None:
    other = {'link': _CID, 'data': b'\x00' * 300}
    root, blocks = read_car(libipld.encode_car([_CID], {_CID: _BLOCK, block_cid(other): other}), 1000)

    assert root == _CID
    assert blocks.get_size(_CID) == len(libipld.encode_dag_cbor(_BLOCK))
    assert dict(blocks) == {_CID: _BLOCK, block_cid(other): other}
    assert len(blocks) == 2
    assert _CID in blocks
    assert block_cid({}) not in blocks


@pytest.mark.parametrize(
    'data',
    [
        b'',
        b'\xff' * 20,
        _CAR[:-1],
        _CAR + b'\x05',
        _car(header={'roots': [_CID], 'version': 2}),
        _car(header={'roots': [], 'version': 1}),
        _car(header={'roots': ['a'], 'version': 1}),
        _car(header=[1]),
        _car(b'\x01\x71'),
        _car(bytes(_CID) + b'\xa0'),
        _car(bytes(CID('bafkreibjfgx2gprinfvicegelk5kosd6y2frmqpqzwqkg7usac74l3t2v4')) + b'x'),
        _car(bytes(_blocks.data_cid(b'\x18\x01')) + b'\x18\x01'),
        _car(bytes(_blocks.data_cid(b'\x9f\xff')) + b'\x9f\xff'),
    ],
    ids=[
        'empty',
        'endless length',
        'cut off',
        'cut off section',
        'version',
        'no root',
        'root is no CID',
        'header is no map',
        'no CID',
        'wrong hash',
        'raw block',
        'not canonical',
        'not DAG-CBOR',
    ],
)
def test_malformed_file(data: bytes) -> None:
    with pytest.raises(CommitVerificationError, match='Invalid CAR file'):
        read_car(data, 1000)


def test_a_block_has_a_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_blocks, 'MAX_BLOCK_SIZE', 100)
    block = {'a': 'b' * 100}

    with pytest.raises(CommitVerificationError, match='over the limit of 100'):
        read_car(libipld.encode_car([_CID], {_CID: _BLOCK, block_cid(block): block}), 1000)


def note_decoding(monkeypatch: pytest.MonkeyPatch) -> t.List[bytes]:
    decoded: t.List[bytes] = []
    decode = libipld.decode_dag_cbor

    def note(data: bytes, **options: t.Any) -> t.Any:
        decoded.append(data)
        return decode(data, **options)

    monkeypatch.setattr(libipld, 'decode_dag_cbor', note)
    return decoded


def test_events_with_the_same_record_do_not_share_it() -> None:
    diff = RepoWriter(DID, PRIVATE_KEY).apply([CreateRecord(COLLECTION, rkey, post('same')) for rkey in 'ab'])
    event = commit_event(diff)
    changes = advance(None, DID, event, verify_commit(event, SIGNING_KEY))
    assert changes is not None

    first, second = changes.events
    assert isinstance(first, RecordEvent)
    assert isinstance(second, RecordEvent)
    assert first.record is not None
    first.record.clear()
    assert second.record == post('same')


def test_operations_can_not_repeat_a_large_record_without_limit() -> None:
    def write(count: int) -> models.ComAtprotoSyncSubscribeRepos.Commit:
        record = post('e' * 190_000)
        writes = [CreateRecord(COLLECTION, f'{number}', record) for number in range(count)]
        return commit_event(RepoWriter(DID, PRIVATE_KEY).apply(writes))

    assert verify_commit(write(10), SIGNING_KEY).inductive
    with pytest.raises(CommitVerificationError, match='over the limit of 2000000'):
        verify_commit(write(11), SIGNING_KEY)


def test_large_repository_is_not_kept_decoded(monkeypatch: pytest.MonkeyPatch) -> None:
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, rkey, post(rkey)) for rkey in 'abc'])

    events = compare(DID, {}, _read_snapshot(writer.export(), DID, SIGNING_KEY)).events
    decoded = note_decoding(monkeypatch)

    assert len(events) == 3
    assert decoded == []
    event = events[1]
    assert isinstance(event, RecordEvent)
    assert event.record == post('b')
    assert len(decoded) == 1
    assert isinstance(events[1:], RepoEvents)
    assert list(events[1:]) == list(events)[1:]


def test_record_that_is_missing_or_no_map() -> None:
    blocks: t.Dict[CID, t.Any] = {}
    data = add_block(blocks, {'e': [entry(f'{COLLECTION}/b', add_block(blocks, [1]))], 'l': None})
    snapshot = _read_snapshot(signed_car(data, blocks)[1], DID, SIGNING_KEY)
    changes = compare(DID, {}, snapshot)
    assert len(changes.events) == 0
    assert changes.counts['invalid_records'] == 1
    assert list(changes.records) == [f'{COLLECTION}/b']

    del blocks[block_cid([1])]
    with pytest.raises(MissingBlockError):
        _read_snapshot(signed_car(data, blocks)[1], DID, SIGNING_KEY)


def test_few_bytes_can_not_stand_for_a_huge_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, f'{number}', post('e' * 20_000)) for number in range(30)])
    assert len(_read_snapshot(writer.export(), DID, SIGNING_KEY).records) == 30

    monkeypatch.setattr(_fetch, 'MAX_COMMIT_SIZE', 0)
    with pytest.raises(CommitVerificationError, match='far larger'):
        _read_snapshot(writer.export(), DID, SIGNING_KEY)

    monkeypatch.setattr(_fetch, '_MAX_RECORDS_EXPANSION', 100)
    assert len(_read_snapshot(writer.export(), DID, SIGNING_KEY).records) == 30

    monkeypatch.setattr(_fetch, '_MAX_KEYS_EXPANSION', 0.001)
    with pytest.raises(CommitVerificationError, match='far larger'):
        _read_snapshot(writer.export(), DID, SIGNING_KEY)
