import typing as t
from collections import ChainMap
from dataclasses import dataclass
from functools import partial

import libipld
from atproto_client import models
from atproto_core.cid import CID
from atproto_lexicon.string_formats import validate_did, validate_nsid, validate_record_key

from atproto_repo._blocks import data_cid
from atproto_repo._mst import Node, Walker, diff_trees
from atproto_repo._tid import next_tid
from atproto_repo.commit import RepoCommit
from atproto_repo.exceptions import InvalidWriteError, MissingBlockError, RepoError
from atproto_repo.tree import MutableTree
from atproto_repo.verify import MAX_COMMIT_OPS, MAX_COMMIT_SIZE

if t.TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

MAX_RECORD_SIZE: t.Final = 1024 * 1024


@dataclass(frozen=True)
class CreateRecord:
    """Write of a record that does not exist."""

    collection: str
    rkey: str
    record: t.Mapping[str, t.Any]  #: Value in the form that DAG-CBOR decodes to.


@dataclass(frozen=True)
class UpdateRecord:
    """Write over a record that exists."""

    collection: str
    rkey: str
    record: t.Mapping[str, t.Any]  #: Value in the form that DAG-CBOR decodes to.


@dataclass(frozen=True)
class DeleteRecord:
    """Removal of a record that exists."""

    collection: str
    rkey: str


Write = t.Union[CreateRecord, UpdateRecord, DeleteRecord]


@dataclass(frozen=True)
class CommitDiff:
    """New commit with all that a `#commit` event needs."""

    commit: RepoCommit
    cid: CID  #: CID of the commit.
    since: t.Optional[str]  #: Revision of the previous commit. None for the first one.
    prev_data: t.Optional[CID]  #: Root of the previous tree. None for the first commit.
    ops: t.List['models.ComAtprotoSyncSubscribeRepos.RepoOp']  #: In the order of the writes.
    car: bytes  #: CAR file with the commit, the records written and the nodes that prove the operations.
    new_blocks: t.Dict[CID, t.Any]  #: Blocks to store: the commit, new nodes and records.
    #: Previous commit and nodes that are no longer used. Records are not listed: equal ones share a block.
    removed_cids: t.FrozenSet[CID]


class RepoWriter:
    """Writes signed commits to a repository.

    One writer at a time may use a repository. It is not safe for concurrent use.

    Example:
        >>> writer = RepoWriter(did, private_key)
        >>> diff = writer.apply([CreateRecord('app.bsky.feed.post', '3kaaaaaaaaa22', {'text': 'Hello'})])
        >>> diff.commit.rev, diff.ops

    Args:
        did: DID of the repository.
        private_key: P-256 or secp256k1 private key of the repository.
        blocks: Decoded blocks of the repository by CID. :meth:`apply` adds and removes blocks here.
        head: CID of the current commit in `blocks`. None for a new repository.

    Raises:
        :class:`atproto_repo.exceptions.RepoError`: If the DID is invalid, or `head` is missing, malformed, or a
            commit of another repository.
    """

    def __init__(
        self,
        did: str,
        private_key: 'EllipticCurvePrivateKey',
        blocks: t.Optional[t.MutableMapping[CID, t.Any]] = None,
        head: t.Optional[CID] = None,
    ) -> None:
        try:
            validate_did(did)
        except ValueError as e:
            raise RepoError(str(e)) from e

        self._did = did
        self._private_key = private_key
        self._blocks: t.MutableMapping[CID, t.Any] = {} if blocks is None else blocks
        self._head = head
        self._commit = None if head is None else RepoCommit.from_block(self._read(head))

        if self._commit is not None and self._commit.did != did:
            raise RepoError(f'Commit {head} is for {self._commit.did}, not {did}')

    @property
    def head(self) -> t.Optional[CID]:
        """Get CID of the current commit. None before the first one."""
        return self._head

    @property
    def commit(self) -> t.Optional[RepoCommit]:
        """Get current commit. None before the first one."""
        return self._commit

    def apply(self, writes: t.Sequence[Write]) -> CommitDiff:
        """Apply writes as one commit. Without writes it only makes a new revision.

        Args:
            writes: Up to 200 writes, each to another record.

        Returns:
            :obj:`CommitDiff`: The new commit.

        Raises:
            :class:`atproto_repo.exceptions.InvalidWriteError`: If a write is invalid or does not fit the repository,
                or the commit is over the limits of the firehose. The repository does not change.
            :class:`atproto_repo.exceptions.MissingBlockError`: If a block of the repository is missing.
        """
        _check_paths(writes)

        previous = self._commit
        tree = MutableTree(self._blocks, None if previous is None else previous.data)
        records: t.Dict[CID, t.Any] = {}
        ops = [_apply_write(write, tree, records) for write in writes]

        commit = RepoCommit(did=self._did, data=tree.root_cid, rev=self._next_rev()).sign(self._private_key)
        cid = commit.cid
        new_blocks = {cid: commit.to_block(), **tree.new_blocks, **records}

        proofs: t.Dict[CID, t.Any] = {}
        for op in ops:
            proofs.update(tree.covering_blocks(op.path))

        car = libipld.encode_car([cid], {**new_blocks, **proofs})
        if len(car) > MAX_COMMIT_SIZE:
            raise InvalidWriteError(f'Commit of {len(car)} bytes is over the limit of {MAX_COMMIT_SIZE}')

        diff = CommitDiff(
            commit=commit,
            cid=cid,
            since=None if previous is None else previous.rev,
            prev_data=None if previous is None else previous.data,
            ops=ops,
            car=car,
            new_blocks=new_blocks,
            removed_cids=self._replaced_cids(commit, new_blocks),
        )
        self._store(diff)

        return diff

    def prove_record(self, collection: str, rkey: str) -> bytes:
        """Get what `com.atproto.sync.getRecord` returns: a proof that the record exists, with it, or does not.

        Returns:
            :obj:`bytes`: CAR file for :func:`atproto_repo.verify_record_proof`.

        Raises:
            :class:`atproto_repo.exceptions.RepoError`: If the repository has no commit yet.
            :class:`atproto_repo.exceptions.MissingBlockError`: If a block of the repository is missing.
        """
        head, commit = self._current()
        path = f'{collection}/{rkey}'
        tree = MutableTree(self._blocks, commit.data)

        blocks = {head: commit.to_block(), **tree.path_blocks(path)}
        cid = tree.get(path)
        if cid is not None:
            blocks[cid] = self._read(cid)

        return libipld.encode_car([head], blocks)

    def export(self) -> bytes:
        """Get what `com.atproto.sync.getRepo` returns: the whole repository at the current commit.

        Returns:
            :obj:`bytes`: CAR file for :meth:`atproto.CAR.from_bytes`.

        Raises:
            :class:`atproto_repo.exceptions.RepoError`: If the repository has no commit yet.
            :class:`atproto_repo.exceptions.MissingBlockError`: If a block of the repository is missing.
        """
        head, commit = self._current()
        blocks = {head: commit.to_block()}
        for entry in Walker(Node(commit.data, self._read)).drain():
            blocks[entry.cid] = self._read(entry.cid)

        return libipld.encode_car([head], blocks)

    def _current(self) -> t.Tuple[CID, RepoCommit]:
        if self._head is None or self._commit is None:
            raise RepoError('Repository has no commit yet')

        return self._head, self._commit

    def _read(self, cid: CID) -> t.Any:
        return _read_block(self._blocks, cid)

    def _next_rev(self) -> str:
        try:
            return next_tid(None if self._commit is None else self._commit.rev)
        except ValueError as e:
            raise InvalidWriteError(str(e)) from e

    def _replaced_cids(self, commit: RepoCommit, new_blocks: t.Mapping[CID, t.Any]) -> t.FrozenSet[CID]:
        if self._head is None or self._commit is None:
            return frozenset()

        old = Node(self._commit.data, self._read)
        new = Node(commit.data, partial(_read_block, ChainMap(dict(new_blocks), self._blocks)))

        # a new record may equal a replaced node
        return frozenset({self._head, *diff_trees(old, new).removed_nodes}.difference(new_blocks))

    def _store(self, diff: CommitDiff) -> None:
        self._blocks.update(diff.new_blocks)
        self._head, self._commit = diff.cid, diff.commit

        # last: a failure leaves unused blocks, not a head without its nodes
        for cid in diff.removed_cids:
            self._blocks.pop(cid, None)


def _read_block(blocks: t.Mapping[CID, t.Any], cid: CID) -> t.Any:
    block = blocks.get(cid)
    if block is None:
        raise MissingBlockError(cid)

    return block


def _check_paths(writes: t.Sequence[Write]) -> None:
    if len(writes) > MAX_COMMIT_OPS:
        raise InvalidWriteError(f'{len(writes)} writes are over the limit of {MAX_COMMIT_OPS} for one commit')
    if len({(write.collection, write.rkey) for write in writes}) != len(writes):
        raise InvalidWriteError('Several writes to the same record')

    for write in writes:
        try:
            validate_nsid(write.collection)
            validate_record_key(write.rkey)
        except ValueError as e:
            raise InvalidWriteError(str(e)) from e


def _has_float(record: t.Any) -> bool:
    todo = [record]
    while todo:
        value = todo.pop()
        if isinstance(value, float):
            return True
        if isinstance(value, dict):
            todo.extend(value.values())
        elif isinstance(value, list):
            todo.extend(value)

    return False


def _apply_write(
    write: Write, tree: MutableTree, records: t.Dict[CID, t.Any]
) -> 'models.ComAtprotoSyncSubscribeRepos.RepoOp':
    path = f'{write.collection}/{write.rkey}'
    if isinstance(write, DeleteRecord):
        return models.ComAtprotoSyncSubscribeRepos.RepoOp(action='delete', path=path, prev=tree.remove(path))

    try:
        data = libipld.encode_dag_cbor(write.record)
    except (TypeError, ValueError, RecursionError) as e:
        raise InvalidWriteError(f'Record {path} has no DAG-CBOR form: {e}') from e

    if len(data) > MAX_RECORD_SIZE:
        raise InvalidWriteError(f'Record {path} of {len(data)} bytes is over the limit of {MAX_RECORD_SIZE}')

    record = libipld.decode_dag_cbor(data)
    if _has_float(record):
        raise InvalidWriteError(f'Record {path} has a float, which the data model does not allow')

    cid = data_cid(data)
    records[cid] = record
    if isinstance(write, UpdateRecord):
        prev = tree.update(path, cid)
        return models.ComAtprotoSyncSubscribeRepos.RepoOp(action='update', path=path, cid=cid, prev=prev)

    tree.insert(path, cid)

    return models.ComAtprotoSyncSubscribeRepos.RepoOp(action='create', path=path, cid=cid)
