import typing as t

import libipld
import pytest
from atproto_core.car import CAR
from atproto_repo import CreateRecord, RepoWriter, verify_record_proof
from atproto_repo._blocks import block_cid
from atproto_repo.exceptions import CommitSignatureError, CommitVerificationError, MissingBlockError

from .repo_builder import (
    COLLECTION,
    DID,
    OTHER_SIGNING_KEY,
    PRIVATE_KEY,
    SIGNING_KEY,
    add_block,
    entry,
    post,
    signed_car,
)


@pytest.fixture(scope='module')
def writer() -> RepoWriter:
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, f'{index:03}', post(str(index))) for index in range(0, 200, 2)])
    return writer


def test_every_record_is_proven_present_or_absent(writer: RepoWriter) -> None:
    for index in range(200):
        rkey = f'{index:03}'
        proof = verify_record_proof(writer.prove_record(COLLECTION, rkey), DID, SIGNING_KEY, COLLECTION, rkey)

        assert proof.commit == writer.commit
        if index % 2:
            assert (proof.cid, proof.value) == (None, None)
        else:
            assert (proof.cid, proof.value) == (block_cid(post(str(index))), post(str(index)))


@pytest.mark.parametrize('rkey', ['100', '101'], ids=['present', 'absent'])
def test_proof_without_any_of_its_blocks_proves_nothing(writer: RepoWriter, rkey: str) -> None:
    car = CAR.from_bytes(writer.prove_record(COLLECTION, rkey))

    for cid in car.blocks:
        rest = {other: block for other, block in car.blocks.items() if other != cid}
        with pytest.raises(MissingBlockError) as e:
            verify_record_proof(libipld.encode_car([car.root], rest), DID, SIGNING_KEY, COLLECTION, rkey)

        assert e.value.cid == cid


def test_proof_of_another_record_proves_nothing(writer: RepoWriter) -> None:
    with pytest.raises(MissingBlockError):
        verify_record_proof(writer.prove_record(COLLECTION, '000'), DID, SIGNING_KEY, COLLECTION, '198')


@pytest.mark.parametrize(
    ('changes', 'error'),
    [
        ({'did': 'did:plc:other'}, CommitVerificationError),
        ({'signing_key': OTHER_SIGNING_KEY}, CommitSignatureError),
        ({'signing_key': 'did:key:z'}, CommitSignatureError),
        ({'collection': 'a/b'}, CommitVerificationError),
        ({'rkey': ''}, CommitVerificationError),
        ({'car': b''}, CommitVerificationError),
        ({'car': bytes(2_000_001)}, CommitVerificationError),
    ],
)
def test_rejected_proofs(writer: RepoWriter, changes: t.Dict[str, t.Any], error: t.Type[Exception]) -> None:
    args: t.Dict[str, t.Any] = {
        'car': writer.prove_record(COLLECTION, '100'),
        'did': DID,
        'signing_key': SIGNING_KEY,
        'collection': COLLECTION,
        'rkey': '100',
    }
    with pytest.raises(error):
        verify_record_proof(**{**args, **changes})


def test_record_that_is_not_a_map() -> None:
    blocks: t.Dict[t.Any, t.Any] = {}
    root = add_block(blocks, {'l': None, 'e': [entry('a.b.c/self', add_block(blocks, ['list']))]})

    with pytest.raises(CommitVerificationError, match='is not a record'):
        verify_record_proof(signed_car(root, blocks)[1], DID, SIGNING_KEY, 'a.b.c', 'self')
