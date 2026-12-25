import typing as t

import libipld
from atproto_crypto.exceptions import DidKeyError, InvalidCompressedPubkeyError, UnsupportedSignatureAlgorithmError
from atproto_crypto.verify import verify_signature
from cryptography.exceptions import UnsupportedAlgorithm

from atproto_repo.exceptions import CommitSignatureError, CommitVerificationError


def encode_unsigned(commit: t.Mapping[str, t.Any]) -> bytes:
    """Get the bytes that the signature of a commit covers."""
    return libipld.encode_dag_cbor({key: value for key, value in commit.items() if key != 'sig'})


def check_signature(commit: t.Mapping[str, t.Any], signing_key: str) -> None:
    """Check the signature of a commit block.

    Raises:
        :class:`atproto_repo.exceptions.CommitVerificationError`: If the commit is not signed.
        :class:`atproto_repo.exceptions.CommitSignatureError`: If the key is unusable or does not match.
    """
    sig = commit.get('sig')
    if not isinstance(sig, bytes):
        raise CommitVerificationError('Commit is not signed')

    try:
        valid = verify_signature(signing_key, encode_unsigned(commit), sig)
    except (
        DidKeyError,
        InvalidCompressedPubkeyError,
        UnsupportedSignatureAlgorithmError,
        UnsupportedAlgorithm,
        ValueError,
    ) as e:
        raise CommitSignatureError(f'Could not verify the commit signature with {signing_key}') from e

    if not valid:
        raise CommitSignatureError('Invalid commit signature')
