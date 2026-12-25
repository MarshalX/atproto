from atproto_core.cid import CID
from atproto_core.exceptions import AtProtocolError, InvalidCARFile, RepoVerificationError


class RepoError(AtProtocolError):
    """Base exception for repository errors."""


class MissingBlockError(RepoError):
    """A block that is needed to answer is not in the given set of blocks.

    Attributes:
        cid: CID of the block.
    """

    def __init__(self, cid: CID) -> None:
        super().__init__(f'Missing block {cid}')
        self.cid = cid


class InvalidTreeError(RepoError, InvalidCARFile):
    """A node of the Merkle search tree is malformed or in the wrong place."""


class InvalidWriteError(RepoError):
    """A write does not fit the repository, such as a create of a record that exists."""


class CommitVerificationError(RepoError, RepoVerificationError):
    """A commit, or the event or the proof that carries it, failed verification."""


class CommitSignatureError(CommitVerificationError):
    """The signing key does not verify the signature of the commit.

    The repository may have a newer key: resolve its DID again without a cache and retry once.
    """


class NotInductiveError(CommitVerificationError):
    """The event lacks what is needed to check it against the previous state of the repository."""
