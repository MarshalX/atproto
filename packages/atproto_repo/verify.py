"""Verification of single events of `com.atproto.sync.subscribeRepos`, as Sync 1.1 defines it."""

import time
import typing as t
from dataclasses import dataclass

from atproto_lexicon.string_formats import validate_nsid, validate_record_key

from atproto_repo._blocks import Blocks, CarBlocks
from atproto_repo._mst import is_valid_key
from atproto_repo._tid import tid_time
from atproto_repo.commit import RepoCommit, read_commit
from atproto_repo.exceptions import CommitVerificationError, MissingBlockError, NotInductiveError
from atproto_repo.tree import MutableTree

if t.TYPE_CHECKING:
    from atproto_client import models

Policy = t.Literal['strict', 'lenient']

MAX_COMMIT_SIZE: t.Final = 2_000_000
MAX_COMMIT_OPS: t.Final = 200
_MAX_SYNC_SIZE: t.Final = 10_000

_MAX_CLOCK_DRIFT_SECONDS: t.Final = 5 * 60


@dataclass(frozen=True)
class Verified:
    """Result of the verification of an event."""

    commit: RepoCommit
    #: Whether the listed operations are proven to be all that changed since the previous state, `prevData`.
    inductive: bool
    #: Blocks of the event, decoded on every access. The record of a create or an update is at the CID of its operation.
    blocks: Blocks


def verify_commit(
    event: 'models.ComAtprotoSyncSubscribeRepos.Commit',
    signing_key: str,
    *,
    policy: Policy = 'strict',
    now: t.Optional[float] = None,
) -> Verified:
    """Verify a `#commit` event on its own.

    Whether `since` and `prevData` continue the last known state of the repository is for the caller to check.

    Example:
        >>> try:
        ...     verified = verify_commit(event, signing_key)
        ... except CommitSignatureError:
        ...     verified = verify_commit(event, fetch_signing_key(event.repo))

    Args:
        event: Event of the firehose.
        signing_key: `did:key` of the repository.
        policy: What to do with an event that has no `prevData` or an operation without `prev`: `strict` raises,
            `lenient` returns a result that is not inductive. All other checks are the same.
        now: Current Unix time in seconds. The time of the system by default.

    Returns:
        :obj:`Verified`: The commit and its blocks. Without `since` and `prevData` it is inductive only if the
            operations create the whole repository.

    Raises:
        :class:`atproto_repo.exceptions.CommitSignatureError`: If the key does not match. It may be outdated.
        :class:`atproto_repo.exceptions.NotInductiveError`: If the policy is `strict` and the event is not inductive.
        :class:`atproto_repo.exceptions.MissingBlockError`: If the event lacks a block that its operations need.
        :class:`atproto_repo.exceptions.InvalidTreeError`: If a node of the tree is malformed.
        :class:`atproto_repo.exceptions.CommitVerificationError`: If the event is invalid in any other way.
    """
    _check_ops(event.ops)

    root, commit, blocks = read_commit(event.blocks, MAX_COMMIT_SIZE, event.repo)
    if root != event.commit:
        raise CommitVerificationError(f'Event is for commit {event.commit}, but its blocks have {root}')

    check_rev(commit, event.rev, now)
    commit.verify(signing_key)
    _check_records_size(event.ops, blocks)

    tree = MutableTree(blocks, commit.data)
    for op in event.ops:
        _check_op_applied(op, tree, blocks)

    inductive = _check_previous_tree(event, tree)
    if not inductive and policy != 'lenient':
        raise NotInductiveError(f'Commit {event.commit} cannot be checked against the previous state')

    return Verified(commit, inductive, blocks)


def verify_sync(
    event: 'models.ComAtprotoSyncSubscribeRepos.Sync', signing_key: str, *, now: t.Optional[float] = None
) -> Verified:
    """Verify a `#sync` event on its own.

    Args:
        event: Event of the firehose.
        signing_key: `did:key` of the repository.
        now: Current Unix time in seconds. The time of the system by default.

    Returns:
        :obj:`Verified`: The commit. It is never inductive: the event declares a state and not how it was reached.

    Raises:
        :class:`atproto_repo.exceptions.CommitSignatureError`: If the key does not match. It may be outdated.
        :class:`atproto_repo.exceptions.CommitVerificationError`: If the event is invalid in any other way.
    """
    _, commit, blocks = read_commit(event.blocks, _MAX_SYNC_SIZE, event.did)
    check_rev(commit, event.rev, now)
    commit.verify(signing_key)

    return Verified(commit, inductive=False, blocks=blocks)


def check_rev(commit: RepoCommit, rev: str, now: t.Optional[float]) -> None:
    """Check the revision against the announced one and the clock."""
    if commit.rev != rev:
        raise CommitVerificationError(f'Commit has rev {commit.rev}, not {rev}')
    if tid_time(commit.rev) > (time.time() if now is None else now) + _MAX_CLOCK_DRIFT_SECONDS:
        raise CommitVerificationError(f'Commit rev {commit.rev} is in the future')


def _check_ops(ops: t.Sequence['models.ComAtprotoSyncSubscribeRepos.RepoOp']) -> None:
    if len(ops) > MAX_COMMIT_OPS:
        raise CommitVerificationError(f'Commit has {len(ops)} operations, over the limit of {MAX_COMMIT_OPS}')
    if len({op.path for op in ops}) != len(ops):
        raise CommitVerificationError('Commit has several operations on the same path')

    for op in ops:
        _check_op(op)


def _check_op(op: 'models.ComAtprotoSyncSubscribeRepos.RepoOp') -> None:
    if op.action not in ('create', 'update', 'delete'):
        raise CommitVerificationError(f'Unknown operation: {op.action}')
    if (op.cid is None) != (op.action == 'delete') or (op.action == 'create' and op.prev is not None):
        raise CommitVerificationError(f'Malformed {op.action} of {op.path}')
    if not is_valid_key(op.path):
        raise CommitVerificationError(f'Invalid path: {op.path}')

    # a record with a path that is no longer allowed can still be deleted
    if op.action != 'delete':
        collection, rkey = op.path.split('/')
        try:
            validate_nsid(collection)
            validate_record_key(rkey)
        except ValueError as e:
            raise CommitVerificationError(f'Invalid path: {op.path}') from e


def _check_records_size(ops: t.Sequence['models.ComAtprotoSyncSubscribeRepos.RepoOp'], blocks: CarBlocks) -> None:
    """Limit the work on operations that share a large record."""
    size = sum(blocks.get_size(op.cid) for op in ops if op.cid is not None and op.cid in blocks)
    if size > MAX_COMMIT_SIZE:
        raise CommitVerificationError(f'Records of {size} bytes are over the limit of {MAX_COMMIT_SIZE}')


def _check_op_applied(op: 'models.ComAtprotoSyncSubscribeRepos.RepoOp', tree: MutableTree, blocks: Blocks) -> None:
    cid = tree.get(op.path)
    if cid != op.cid:
        raise CommitVerificationError(f'Tree has {cid} at {op.path} after the {op.action}, not {op.cid}')
    if cid is None:
        return
    if cid not in blocks:
        raise MissingBlockError(cid)
    if not isinstance(blocks[cid], dict):
        raise CommitVerificationError(f'Block {cid} is not a record')


def _check_previous_tree(event: 'models.ComAtprotoSyncSubscribeRepos.Commit', tree: MutableTree) -> bool:
    """Undo the operations and compare the tree with the previous one.

    Returns:
        Whether the event has all that it takes.
    """
    if any(op.prev is None for op in event.ops if op.action != 'create'):
        return False

    if event.prev_data is not None:
        _undo_ops(event.ops, tree)
        if tree.root_cid != event.prev_data:
            raise CommitVerificationError(f'Operations do not lead back to the previous tree {event.prev_data}')

        return True

    if event.since is not None or any(op.action != 'create' for op in event.ops):
        return False

    return _creates_whole_tree(event.ops, tree)


def _creates_whole_tree(ops: t.Sequence['models.ComAtprotoSyncSubscribeRepos.RepoOp'], tree: MutableTree) -> bool:
    try:
        _undo_ops(ops, tree)
        return tree.root_cid == MutableTree().root_cid
    except MissingBlockError:
        return False


def _undo_ops(ops: t.Sequence['models.ComAtprotoSyncSubscribeRepos.RepoOp'], tree: MutableTree) -> None:
    for op in ops:
        if op.prev is None:
            tree.remove(op.path)
        elif op.action == 'delete':
            tree.insert(op.path, op.prev)
        else:
            tree.update(op.path, op.prev)
