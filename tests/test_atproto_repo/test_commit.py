import typing as t

import pytest
from atproto_core.cid import CID
from atproto_crypto.did import private_key_to_did_key
from atproto_crypto.exceptions import UnsupportedKeyTypeError
from atproto_repo import RepoCommit
from atproto_repo._tid import next_tid, tid_time
from atproto_repo.exceptions import CommitSignatureError, CommitVerificationError
from cryptography.hazmat.primitives.asymmetric import ec

from .repo_builder import DID, OTHER_SIGNING_KEY, P256_PRIVATE_KEY, PRIVATE_KEY, REV, SIGNING_KEY, value_cid

_DATA = value_cid('data')
_COMMIT = RepoCommit(did=DID, data=_DATA, rev=REV)
_SECP256K1_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


@pytest.mark.parametrize('private_key', [PRIVATE_KEY, P256_PRIVATE_KEY], ids=['K-256', 'P-256'])
def test_sign_and_verify(private_key: ec.EllipticCurvePrivateKey) -> None:
    commit = _COMMIT.sign(private_key)

    commit.verify(private_key_to_did_key(private_key))
    with pytest.raises(CommitSignatureError, match='Invalid commit signature'):
        commit.verify(OTHER_SIGNING_KEY)

    assert RepoCommit.from_block(commit.to_block()) == commit
    assert commit.cid != _COMMIT.cid


def test_verify_rejects_malleated_signature() -> None:
    commit = _COMMIT.sign(PRIVATE_KEY)
    assert commit.sig is not None
    high_s = _SECP256K1_ORDER - int.from_bytes(commit.sig[32:], 'big')
    malleated = RepoCommit(did=DID, data=_DATA, rev=REV, sig=commit.sig[:32] + high_s.to_bytes(32, 'big'))

    with pytest.raises(CommitSignatureError):
        malleated.verify(SIGNING_KEY)


@pytest.mark.parametrize(
    'signing_key', ['', 'did:key:', 'did:key:z', 'did:key:zQ3sh', 'did:web:example.com', SIGNING_KEY[:-1]]
)
def test_verify_with_an_unusable_key(signing_key: str) -> None:
    with pytest.raises(CommitSignatureError, match='Could not verify'):
        _COMMIT.sign(PRIVATE_KEY).verify(signing_key)


def test_verify_unsigned() -> None:
    with pytest.raises(CommitVerificationError, match='not signed') as e:
        _COMMIT.verify(SIGNING_KEY)

    assert not isinstance(e.value, CommitSignatureError)  # another key would not help


def test_sign_with_another_curve() -> None:
    with pytest.raises(UnsupportedKeyTypeError):
        _COMMIT.sign(ec.generate_private_key(ec.SECP384R1()))


@pytest.mark.parametrize(
    'changes',
    [
        {'version': 2},
        {'version': True},
        {'version': 3.0},
        {'did': 'alice.test'},
        {'did': None},
        {'data': str(_DATA)},
        {'prev': 1},
        {'rev': '3kaaaaaaaaa2'},
        {'rev': '3kaaaaaaaaa22\n'},
        {'rev': None},
        {'sig': 'sig'},
        {'extra': 1},
    ],
)
def test_from_block_rejects_malformed_commit(changes: t.Dict[str, t.Any]) -> None:
    with pytest.raises(CommitVerificationError):
        RepoCommit.from_block({**_COMMIT.sign(PRIVATE_KEY).to_block(), **changes})


@pytest.mark.parametrize('block', [None, [], 'commit', {}, _COMMIT.to_block()])
def test_from_block_rejects_other_blocks(block: object) -> None:
    with pytest.raises(CommitVerificationError, match='not a signed repo commit'):
        RepoCommit.from_block(block)


def test_cid_is_of_dag_cbor() -> None:
    assert isinstance(_COMMIT.cid, CID)
    assert (_COMMIT.cid.version, _COMMIT.cid.codec, _COMMIT.cid.hash.code) == (1, 0x71, 0x12)


def test_tids_only_grow(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1_765_000_000.123456
    monkeypatch.setattr('time.time_ns', lambda: 1_765_000_000_123_456_000)
    first = next_tid()
    second = next_tid(first)

    assert tid_time(first) == pytest.approx(now, abs=1e-5)
    assert first < second

    monkeypatch.setattr('time.time_ns', lambda: 1_000_000_000_000_000_000)
    third = next_tid(second)
    assert second < third
    assert tid_time(third) == pytest.approx(now, abs=1e-5)


def test_tid_after_the_last_one() -> None:
    with pytest.raises(ValueError, match='No TID comes after'):
        next_tid('jzzzzzzzzzzzz')
