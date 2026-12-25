import random
import typing as t

import pytest
import typing_extensions as te
from atproto_core.car import CAR
from atproto_core.cid import CID
from atproto_crypto.did import private_key_to_did_key
from atproto_repo import CreateRecord, DeleteRecord, MutableTree, RepoWriter, UpdateRecord, verify_commit
from atproto_repo._blocks import block_cid
from atproto_repo.exceptions import CommitVerificationError, InvalidWriteError, MissingBlockError, RepoError
from cryptography.hazmat.primitives.asymmetric import ec

from tests.test_atproto_core.car_builder import build_mst

from .repo_builder import (
    COLLECTION,
    DID,
    P256_PRIVATE_KEY,
    PRIVATE_KEY,
    SIGNING_KEY,
    Blocks,
    commit_event,
    post,
    value_cid,
)


def test_ops_and_previous_state() -> None:
    writer = RepoWriter(DID, PRIVATE_KEY)
    first = writer.apply([CreateRecord(COLLECTION, 'a', post('a')), CreateRecord(COLLECTION, 'b', post('b'))])
    second = writer.apply(
        [
            UpdateRecord(COLLECTION, 'a', post('new')),
            DeleteRecord(COLLECTION, 'b'),
            CreateRecord(COLLECTION, 'c', post('c')),
        ]
    )

    assert (first.since, first.prev_data) == (None, None)
    assert [(op.action, op.path, op.cid, op.prev) for op in first.ops] == [
        ('create', f'{COLLECTION}/a', block_cid(post('a')), None),
        ('create', f'{COLLECTION}/b', block_cid(post('b')), None),
    ]

    assert (second.since, second.prev_data) == (first.commit.rev, first.commit.data)
    assert [(op.action, op.path, op.cid, op.prev) for op in second.ops] == [
        ('update', f'{COLLECTION}/a', block_cid(post('new')), block_cid(post('a'))),
        ('delete', f'{COLLECTION}/b', None, block_cid(post('b'))),
        ('create', f'{COLLECTION}/c', block_cid(post('c')), None),
    ]

    assert (writer.head, writer.commit) == (second.cid, second.commit)
    assert CAR.from_bytes(second.car).root == second.cid
    assert second.commit.rev > first.commit.rev


@pytest.mark.parametrize('private_key', [PRIVATE_KEY, P256_PRIVATE_KEY], ids=['K-256', 'P-256'])
@pytest.mark.parametrize('seed', range(6))
def test_random_commits(seed: int, private_key: ec.EllipticCurvePrivateKey) -> None:
    rng = random.Random(seed)  # noqa: S311
    signing_key = private_key_to_did_key(private_key)
    blocks: Blocks = {}
    writer = RepoWriter(DID, private_key, blocks)
    records: t.Dict[str, t.Dict[str, t.Any]] = {}
    mirror: t.Optional[CAR] = None

    for _ in range(25):
        writes: t.List[t.Union[CreateRecord, UpdateRecord, DeleteRecord]] = []
        for number in rng.sample(range(150), rng.choice([0, 1, 1, 2, 5, 40])):
            rkey, record = f'{number:04}', post(str(rng.randrange(20)))
            if rkey not in records:
                writes.append(CreateRecord(COLLECTION, rkey, record))
            elif rng.random() < 0.6:
                writes.append(DeleteRecord(COLLECTION, rkey))
                del records[rkey]
                continue
            else:
                writes.append(UpdateRecord(COLLECTION, rkey, record))
            records[rkey] = record

        diff = writer.apply(writes)
        assert diff.commit.data == build_mst({f'{COLLECTION}/{k}': block_cid(v) for k, v in records.items()}, {})
        assert verify_commit(commit_event(diff), signing_key).inductive

        snapshot = CAR.from_bytes(writer.export())
        assert {record.rkey: record.value for record in snapshot.records()} == records
        assert snapshot.blocks.keys() <= blocks.keys()
        if mirror is not None:
            update = mirror.diff(CAR.from_bytes(diff.car), signing_key)
            assert {(write.action, write.rkey) for write in update.writes} == {
                (op.action, op.path.split('/')[1]) for op in diff.ops if op.cid != op.prev
            }
            assert mirror.apply(update).blocks.keys() == snapshot.blocks.keys()

        mirror = snapshot

    record_cids = {cid for cid, block in blocks.items() if '$type' in block}
    assert mirror is not None
    assert blocks.keys() - record_cids == mirror.blocks.keys() - record_cids  # nothing stale but records


def test_writer_continues_a_stored_repository() -> None:
    blocks: Blocks = {}
    first = RepoWriter(DID, PRIVATE_KEY, blocks).apply([CreateRecord(COLLECTION, 'a', post('a'))])
    second = RepoWriter(DID, PRIVATE_KEY, blocks, first.cid).apply([DeleteRecord(COLLECTION, 'a')])

    assert second.since == first.commit.rev
    assert second.commit.data == MutableTree().root_cid
    assert first.cid in second.removed_cids
    assert verify_commit(commit_event(second), SIGNING_KEY).inductive


def test_writer_rejects_a_wrong_start() -> None:
    blocks: Blocks = {}
    head = RepoWriter(DID, PRIVATE_KEY, blocks).apply([]).cid

    with pytest.raises(MissingBlockError):
        RepoWriter(DID, PRIVATE_KEY, blocks, value_cid('none'))
    with pytest.raises(RepoError, match='not did:plc:other'):
        RepoWriter('did:plc:other', PRIVATE_KEY, blocks, head)
    with pytest.raises(RepoError, match='Invalid DID'):
        RepoWriter('alice.test', PRIVATE_KEY)
    with pytest.raises(CommitVerificationError):
        RepoWriter(DID, PRIVATE_KEY, {head: {}}, head)


@pytest.mark.parametrize(
    ('writes', 'error'),
    [
        ([CreateRecord(COLLECTION, 'a', post('a'))], 'already exists'),
        ([CreateRecord(COLLECTION, 'b', post('b')), UpdateRecord(COLLECTION, 'c', post('c'))], 'does not exist'),
        ([DeleteRecord(COLLECTION, 'c')], 'does not exist'),
        ([DeleteRecord(COLLECTION, 'a'), CreateRecord(COLLECTION, 'a', post('b'))], 'same record'),
        ([CreateRecord('posts', 'b', post('b'))], 'NSID'),
        ([CreateRecord(COLLECTION, '..', post('b'))], 'record key'),
        ([CreateRecord(COLLECTION, 'b', {'value': object()})], 'no DAG-CBOR form'),
        ([CreateRecord(COLLECTION, 'b', {'nested': [{'value': 1.5}]})], 'has a float'),
        ([CreateRecord(COLLECTION, 'b', post('b' * 2**20))], 'limit of 1048576'),
        ([CreateRecord(COLLECTION, f'{index}', post('b')) for index in range(201)], 'limit of 200'),
        ([CreateRecord(COLLECTION, rkey, post(rkey * 1_000_000)) for rkey in 'bc'], 'limit of 2000000'),
    ],
)
def test_rejected_writes_change_nothing(
    writes: t.List[t.Union[CreateRecord, UpdateRecord, DeleteRecord]], error: str
) -> None:
    blocks: Blocks = {}
    writer = RepoWriter(DID, PRIVATE_KEY, blocks)
    writer.apply([CreateRecord(COLLECTION, 'a', post('a'))])
    state = (writer.head, writer.commit, dict(blocks))

    with pytest.raises(InvalidWriteError, match=error):
        writer.apply(writes)

    assert (writer.head, writer.commit, blocks) == state


def test_equal_records_share_a_block() -> None:
    blocks: t.Dict[CID, t.Any] = {}
    writer = RepoWriter(DID, PRIVATE_KEY, blocks)
    writer.apply([CreateRecord(COLLECTION, 'a', post('same')), CreateRecord(COLLECTION, 'b', post('same'))])
    diff = writer.apply([DeleteRecord(COLLECTION, 'a')])

    assert block_cid(post('same')) not in diff.removed_cids
    assert CAR.from_bytes(writer.export()).get_record(COLLECTION, 'b') == post('same')


def test_record_changed_after_the_write() -> None:
    writer = RepoWriter(DID, PRIVATE_KEY)
    record = post('a')
    writer.apply([CreateRecord(COLLECTION, 'a', record)])
    record['text'] = 'changed'

    assert CAR.from_bytes(writer.export()).get_record(COLLECTION, 'a') == post('a')


def test_repository_without_commits() -> None:
    writer = RepoWriter(DID, PRIVATE_KEY)

    assert (writer.head, writer.commit) == (None, None)
    with pytest.raises(RepoError, match='no commit yet'):
        writer.export()
    with pytest.raises(RepoError, match='no commit yet'):
        writer.prove_record(COLLECTION, 'a')


class _FailingBlocks(t.Dict[CID, t.Any]):
    fails = False

    @te.override
    def pop(self, key: CID, *default: t.Any) -> t.Any:
        if self.fails:
            raise OSError('disk')

        return super().pop(key, *default)


def test_repository_survives_a_failed_removal_of_blocks() -> None:
    blocks = _FailingBlocks()
    writer = RepoWriter(DID, PRIVATE_KEY, blocks)
    writer.apply([CreateRecord(COLLECTION, 'a', post('a'))])

    blocks.fails = True
    with pytest.raises(OSError, match='disk'):
        writer.apply([CreateRecord(COLLECTION, 'b', post('b'))])
    blocks.fails = False

    writer.apply([CreateRecord(COLLECTION, 'c', post('c'))])
    assert [record.rkey for record in CAR.from_bytes(writer.export()).records()] == ['a', 'b', 'c']


def test_record_that_equals_a_replaced_node_is_kept() -> None:
    blocks: Blocks = {}
    writer = RepoWriter(DID, PRIVATE_KEY, blocks)
    first = writer.apply([CreateRecord(COLLECTION, 'a', post('a'))])
    node = blocks[first.commit.data]

    diff = writer.apply([CreateRecord(COLLECTION, 'b', node)])

    assert first.commit.data not in diff.removed_cids
    assert CAR.from_bytes(writer.export()).get_record(COLLECTION, 'b') == node
