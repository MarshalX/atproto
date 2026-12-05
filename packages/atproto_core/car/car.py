import re
import typing as t
from dataclasses import dataclass

import libipld

from atproto_core.car._mst import Leaf, Node, ReadBlock, TreeDiff, Walker, diff_trees, record_cids
from atproto_core.cid import CID
from atproto_core.exceptions import InvalidCARFile, RepoVerificationError

Blocks = t.Dict[CID, t.Dict[str, t.Any]]

_COMMIT_VERSION: t.Final = 3
_TID: t.Final = re.compile(r'[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}')


@dataclass(frozen=True)
class RecordWrite:
    """A record that a commit created, updated or deleted."""

    action: t.Literal['create', 'update', 'delete']
    collection: str
    rkey: str
    cid: CID  #: The record written, or the one deleted.
    prev: t.Optional[CID] = None  #: The record an update replaced.


class RepoRecord(t.NamedTuple):
    """A record of a repository, as :meth:`CAR.records` yields it."""

    collection: str
    rkey: str
    cid: CID
    value: t.Dict[str, t.Any]


@dataclass(frozen=True)
class RepoDiff:
    """Changes of a commit. Made by :meth:`CAR.diff`, applied by :meth:`CAR.apply`."""

    prev: CID  #: The commit the diff starts from.
    commit: CID  #: The commit the diff leads to.
    rev: str  #: Revision of :attr:`commit`.
    writes: t.List[RecordWrite]  #: In the order of the tree: by `collection/rkey`.
    new_blocks: Blocks
    removed_cids: t.FrozenSet[CID]


class CAR:
    """CAR file."""

    def __init__(self, root: CID, blocks: Blocks) -> None:
        self._root = root
        self._blocks = blocks

    @property
    def root(self) -> CID:
        """Get root."""
        return self._root

    @property
    def blocks(self) -> Blocks:
        """Get blocks."""
        return self._blocks

    @classmethod
    def from_bytes(cls, data: bytes) -> 'CAR':
        """Decode CAR file.

        Note:
            You could pass as `data` response of `client.com.atproto.sync.get_repo`, for example.
            And other responses of methods in the `sync` namespace.

        Example:
            >>> from atproto import CAR, Client
            >>> client = Client()
            >>> client.login('my-handle', 'my-password')
            >>> repo = client.com.atproto.sync.get_repo({'did': client.me.did})
            >>> car_file = CAR.from_bytes(repo)
            >>> print(car_file.root)
            >>> print(car_file.blocks)

        Args:
            data: Content of the CAR file.

        Returns:
            :obj:`atproto.CAR`: Parsed CAR file.
        """
        header, blocks = libipld.decode_car(data)

        roots = header.get('roots')
        if isinstance(roots, list) and len(roots) and isinstance(roots[0], CID):
            # The first element of the CAR roots metadata array must be the CID of the most relevant Commit object.
            # For a generic export, this is the current (most recent) commit.
            # Additional CIDs may also be present in the roots array, with (for now) undefined meaning or order.
            root: CID = roots[0]
        else:
            raise InvalidCARFile('Invalid CAR file. Expected at least one root.')

        return cls(root=root, blocks=blocks)

    def to_bytes(self) -> bytes:
        """Encode CAR file, the counterpart of :meth:`from_bytes`.

        Example:
            >>> with open('repo.car', 'wb') as f:
            ...     f.write(car_file.to_bytes())

        Returns:
            :obj:`bytes`: CARv1 file with :attr:`root` as its only root and the blocks in the order of :attr:`blocks`.

        Raises:
            :class:`atproto.exceptions.InvalidCARFile`: If a block does not hash to its CID.
        """
        return _encode_car(self._root, self._blocks)

    def get_record(self, collection: str, rkey: str) -> t.Optional[t.Dict[str, t.Any]]:
        """Get a record, reading only the path of the tree to it.

        Example:
            >>> profile = car.get_record('app.bsky.actor.profile', 'self')

        Returns:
            The record, or None if the repository has no record at that path.

        Raises:
            :class:`atproto.exceptions.InvalidCARFile`: If a block on the path is missing or malformed.
        """
        cid = self._tree().find(f'{collection}/{rkey}')
        if cid is None:
            return None

        record: t.Dict[str, t.Any] = _reader(self._blocks)(cid)
        return record

    def records(self) -> t.Iterator[RepoRecord]:
        """Iterate over every record, ordered by `collection/rkey`.

        Example:
            >>> for record in car.records():
            ...     print(record.collection, record.rkey, record.value)

        Raises:
            :class:`atproto.exceptions.InvalidCARFile`: If a block of the repository is missing or malformed.
        """
        read = _reader(self._blocks)
        for entry in Walker(self._tree()).drain():
            if isinstance(entry, Leaf):
                yield RepoRecord(*_split_key(entry.key), entry.cid, read(entry.cid))

    def diff(self, update: 'CAR', signing_key: t.Optional[str] = None) -> RepoDiff:
        """Verify `update` as a later commit of this repository and get what it changes.

        `update` is what `com.atproto.sync.getRepo` returns with `since` set to the rev of this snapshot. Only the
        changed parts of the tree are read: the snapshot itself is trusted.

        Example:
            >>> diff = snapshot.diff(CAR.from_bytes(client.com.atproto.sync.get_repo({'did': did, 'since': rev})))
            >>> for write in diff.writes:
            ...     print(write.action, write.collection, write.rkey)
            >>> snapshot = snapshot.apply(diff)

        Args:
            update: CAR of the repository at a later commit.
            signing_key: `did:key` of the repository, to verify the signature of the new commit.

        Returns:
            :obj:`RepoDiff`: Record writes and the blocks to add and remove.

        Raises:
            :class:`atproto.exceptions.InvalidCARFile`: If a block is missing, does not match its CID, or is not a
                valid commit (version 3) or MST node.
            :class:`atproto.exceptions.RepoVerificationError`: If the new commit is for another DID, is not newer,
                or has an invalid signature.
        """
        _encode_car(update.root, update.blocks)  # checks the hash of every block

        read_old = _reader(self._blocks)
        read_new = _reader(update.blocks, self._blocks)

        old = _read_commit(read_old, self._root)
        new = _read_commit(read_new, update.root)
        if new['did'] != old['did']:
            raise RepoVerificationError(f'Commit is for {new["did"]}, not {old["did"]}')
        if update.root != self._root and new['rev'] <= old['rev']:
            raise RepoVerificationError(f'Commit rev {new["rev"]} is not newer than {old["rev"]}')
        if signing_key is not None:
            _verify_signature(new, signing_key)

        tree = diff_trees(Node(old['data'], read_old), Node(new['data'], read_new))

        new_cids = [*tree.new_nodes, *(cid for cid in tree.written_records() if cid not in self._blocks)]
        removed_cids = {*tree.removed_nodes, *_unused_records(tree, new['data'], read_new)}
        if update.root != self._root:
            new_cids.append(update.root)
            removed_cids.add(self._root)

        return RepoDiff(
            prev=self._root,
            commit=update.root,
            rev=new['rev'],
            writes=_writes(tree),
            new_blocks={cid: read_new(cid) for cid in new_cids},
            removed_cids=frozenset(removed_cids),
        )

    def apply(self, diff: RepoDiff) -> 'CAR':
        """Apply a diff made by :meth:`diff` on this snapshot.

        Returns:
            :obj:`atproto.CAR`: Snapshot at the new commit, with the new blocks after the ones it kept.

        Raises:
            :class:`atproto.exceptions.RepoVerificationError`: If the diff starts from another commit.
        """
        if diff.prev != self._root:
            raise RepoVerificationError(f'Diff starts from commit {diff.prev}, not {self._root}')

        kept = {cid: block for cid, block in self._blocks.items() if cid not in diff.removed_cids}

        return CAR(root=diff.commit, blocks={**kept, **diff.new_blocks})

    def _tree(self) -> Node:
        read = _reader(self._blocks)

        commit = read(self._root)
        if not (isinstance(commit, dict) and isinstance(commit.get('data'), CID)):
            raise InvalidCARFile(f'Block {self._root} is not a repo commit')

        return Node(commit['data'], read)


def _reader(*sources: Blocks) -> ReadBlock:
    def read(cid: CID) -> t.Any:
        for blocks in sources:
            if cid in blocks:
                return blocks[cid]

        raise InvalidCARFile(f'Missing block {cid}')

    return read


def _unused_records(tree: TreeDiff, root: CID, read: ReadBlock) -> t.Set[CID]:
    unused = tree.dropped_records().difference(tree.written_records())
    if unused:
        unused -= record_cids(root, read)  # equal records share a block

    return unused


def _writes(tree: TreeDiff) -> t.List[RecordWrite]:
    writes = {key: RecordWrite('create', *_split_key(key), cid) for key, cid in tree.created.items()}
    writes.update((key, RecordWrite('update', *_split_key(key), new, old)) for key, (old, new) in tree.updated.items())
    writes.update((key, RecordWrite('delete', *_split_key(key), cid)) for key, cid in tree.deleted.items())

    return [writes[key] for key in sorted(writes)]


def _split_key(key: str) -> t.Tuple[str, str]:
    collection, rkey = key.split('/')
    return collection, rkey


def _encode_car(root: CID, blocks: Blocks) -> bytes:
    try:
        return libipld.encode_car([root], blocks, verify=True)
    except ValueError as e:
        raise InvalidCARFile(str(e)) from e


def _read_commit(read: ReadBlock, cid: CID) -> t.Dict[str, t.Any]:
    commit = read(cid)
    if not (isinstance(commit, dict) and isinstance(commit.get('did'), str) and isinstance(commit.get('data'), CID)):
        raise InvalidCARFile(f'Block {cid} is not a repo commit')

    version = commit.get('version')
    if type(version) is not int or version != _COMMIT_VERSION:
        raise InvalidCARFile(f'Commit {cid} is not of version {_COMMIT_VERSION}')

    rev = commit.get('rev')
    if not (isinstance(rev, str) and _TID.fullmatch(rev)):
        raise InvalidCARFile(f'Commit {cid} does not have a TID as its rev')

    return commit


def _verify_signature(commit: t.Dict[str, t.Any], signing_key: str) -> None:
    # imported on use: `cryptography` is slow to import
    from atproto_crypto.exceptions import DidKeyError, InvalidCompressedPubkeyError, UnsupportedSignatureAlgorithmError
    from atproto_crypto.verify import verify_signature
    from cryptography.exceptions import UnsupportedAlgorithm

    sig = commit.get('sig')
    if not isinstance(sig, bytes):
        raise RepoVerificationError('Commit is not signed')

    unsigned = libipld.encode_dag_cbor({key: value for key, value in commit.items() if key != 'sig'})
    try:
        valid = verify_signature(signing_key, unsigned, sig)
    except (
        DidKeyError,
        InvalidCompressedPubkeyError,
        UnsupportedSignatureAlgorithmError,
        UnsupportedAlgorithm,
        ValueError,
    ) as e:
        raise RepoVerificationError(f'Could not verify the commit signature with {signing_key}') from e

    if not valid:
        raise RepoVerificationError('Invalid commit signature')
