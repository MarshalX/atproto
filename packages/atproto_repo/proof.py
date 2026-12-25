import typing as t
from dataclasses import dataclass

from atproto_core.cid import CID

from atproto_repo._mst import is_valid_key
from atproto_repo.commit import RepoCommit, read_commit
from atproto_repo.exceptions import CommitVerificationError, MissingBlockError
from atproto_repo.tree import MutableTree

_MAX_PROOF_SIZE: t.Final = 2_000_000


@dataclass(frozen=True)
class RecordProof:
    """What a repository has at the path of a record."""

    commit: RepoCommit
    cid: t.Optional[CID]  #: CID of the record. None if the record does not exist.
    value: t.Optional[t.Dict[str, t.Any]]  #: The record. None if it does not exist.


def verify_record_proof(car: bytes, did: str, signing_key: str, collection: str, rkey: str) -> RecordProof:
    """Verify a response of `com.atproto.sync.getRecord`: that a repository has a record or does not have it.

    Example:
        >>> car = client.com.atproto.sync.get_record({'did': did, 'collection': collection, 'rkey': rkey})
        >>> proof = verify_record_proof(car, did, signing_key, collection, rkey)
        >>> if proof.value is None:
        ...     print('There is no such record')

    Args:
        car: CAR file with the commit, the nodes on the path to the record, and the record.
        did: DID of the repository.
        signing_key: `did:key` of the repository.
        collection: NSID of the collection.
        rkey: Record key.

    Returns:
        :obj:`RecordProof`: The record with its CID, or None for both if it is proven to be absent.

    Raises:
        :class:`atproto_repo.exceptions.CommitSignatureError`: If the key does not match. It may be outdated.
        :class:`atproto_repo.exceptions.MissingBlockError`: If the file proves neither.
        :class:`atproto_repo.exceptions.InvalidTreeError`: If a node of the tree is malformed.
        :class:`atproto_repo.exceptions.CommitVerificationError`: If the file is invalid in any other way.
    """
    path = f'{collection}/{rkey}'
    if not is_valid_key(path):
        raise CommitVerificationError(f'Invalid path: {path}')

    _, commit, blocks = read_commit(car, _MAX_PROOF_SIZE, did)
    commit.verify(signing_key)

    cid = MutableTree(blocks, commit.data).get(path)
    if cid is None:
        return RecordProof(commit, cid=None, value=None)
    if cid not in blocks:
        raise MissingBlockError(cid)

    value = blocks[cid]
    if not isinstance(value, dict):
        raise CommitVerificationError(f'Block {cid} is not a record')

    return RecordProof(commit, cid, value)
