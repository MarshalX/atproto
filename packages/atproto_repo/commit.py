import typing as t
from dataclasses import dataclass, replace

from atproto_core.cid import CID
from atproto_lexicon.string_formats import validate_did, validate_tid

from atproto_repo._blocks import CarBlocks, block_cid, read_car
from atproto_repo._signature import check_signature, encode_unsigned
from atproto_repo.exceptions import CommitVerificationError, MissingBlockError

if t.TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

COMMIT_VERSION: t.Final = 3

_FIELDS: t.Final = frozenset({'did', 'version', 'data', 'rev', 'prev', 'sig'})


@dataclass(frozen=True)
class RepoCommit:
    """Commit of a repository, version 3.

    Example:
        >>> commit = RepoCommit(did='did:plc:...', data=tree.root_cid, rev='3kaaaaaaaaa22').sign(private_key)
        >>> commit.verify(signing_key)
    """

    did: str
    data: CID  #: Root of the tree.
    rev: str  #: Revision, a TID that only grows.
    prev: t.Optional[CID] = None  #: Previous commit. Not used since version 3, but part of what is signed.
    sig: t.Optional[bytes] = None

    @classmethod
    def from_block(cls, block: t.Any) -> 'RepoCommit':
        """Read a signed commit from its decoded block. The signature is not verified.

        Raises:
            :class:`atproto_repo.exceptions.CommitVerificationError`: If the block is not a commit of version 3.
        """
        if not isinstance(block, dict) or block.keys() != _FIELDS:
            raise CommitVerificationError('Block is not a signed repo commit')

        fields = t.cast('t.Dict[str, object]', block)
        version = fields['version']
        if type(version) is not int or version != COMMIT_VERSION:
            raise CommitVerificationError(f'Commit is not of version {COMMIT_VERSION}')

        did, rev, sig = fields['did'], fields['rev'], fields['sig']
        if not (isinstance(did, str) and isinstance(rev, str) and isinstance(sig, bytes)):
            raise CommitVerificationError('Commit has a field of the wrong type')

        data, prev = fields['data'], fields['prev']
        if not (isinstance(data, CID) and (prev is None or isinstance(prev, CID))):
            raise CommitVerificationError('Commit has a field of the wrong type')

        try:
            validate_did(did)
            validate_tid(rev)
        except ValueError as e:
            raise CommitVerificationError(f'Invalid commit: {e}') from e

        return cls(did=did, data=data, rev=rev, prev=prev, sig=sig)

    def to_block(self) -> t.Dict[str, t.Any]:
        """Get the block to encode as DAG-CBOR. It has no `sig` until the commit is signed."""
        block: t.Dict[str, t.Any] = {
            'did': self.did,
            'version': COMMIT_VERSION,
            'data': self.data,
            'rev': self.rev,
            'prev': self.prev,
        }
        if self.sig is not None:
            block['sig'] = self.sig

        return block

    @property
    def cid(self) -> CID:
        """Get CID."""
        return block_cid(self.to_block())

    def sign(self, private_key: 'EllipticCurvePrivateKey') -> 'RepoCommit':
        """Get this commit with a signature.

        Args:
            private_key: P-256 or secp256k1 private key of the repository.

        Raises:
            :class:`atproto_crypto.exceptions.UnsupportedKeyTypeError`: If the key is on another curve.
        """
        # imported on use: `cryptography` is slow to import
        from atproto_crypto.algs import get_private_key_algorithm

        algorithm = get_private_key_algorithm(private_key)

        return replace(self, sig=algorithm.sign(private_key, encode_unsigned(self.to_block())))

    def verify(self, signing_key: str) -> None:
        """Verify the signature.

        Args:
            signing_key: `did:key` of the repository, P-256 or secp256k1.

        Raises:
            :class:`atproto_repo.exceptions.CommitVerificationError`: If the commit is not signed.
            :class:`atproto_repo.exceptions.CommitSignatureError`: If the key is unusable or does not match.
        """
        check_signature(self.to_block(), signing_key)


def read_commit(car: bytes, max_size: int, did: str) -> t.Tuple[CID, RepoCommit, CarBlocks]:
    """Read the commit at the root of an untrusted CAR file. The signature is not verified.

    Returns:
        CID of the commit, the commit, and all blocks of the file, each checked against its CID.

    Raises:
        :class:`atproto_repo.exceptions.MissingBlockError`: If the file has no block for its root.
        :class:`atproto_repo.exceptions.CommitVerificationError`: If the file or the commit is invalid, or the commit
            is of another repository.
    """
    root, blocks = read_car(car, max_size)
    if root not in blocks:
        raise MissingBlockError(root)

    commit = RepoCommit.from_block(blocks[root])
    if commit.did != did:
        raise CommitVerificationError(f'Commit is for {commit.did}, not {did}')

    return root, commit, blocks
