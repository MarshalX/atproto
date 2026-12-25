"""Repositories: the Merkle search tree, signed commits, writes, and verification of Sync 1.1 events."""

import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_repo.commit import RepoCommit
    from atproto_repo.proof import RecordProof, verify_record_proof
    from atproto_repo.tree import MutableTree
    from atproto_repo.verify import Policy, Verified, verify_commit, verify_sync
    from atproto_repo.writer import CommitDiff, CreateRecord, DeleteRecord, RepoWriter, UpdateRecord, Write

# `atproto_core.car` imports this package for the tree only
__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_repo.commit': ('RepoCommit',),
        'atproto_repo.proof': ('RecordProof', 'verify_record_proof'),
        'atproto_repo.tree': ('MutableTree',),
        'atproto_repo.verify': ('Policy', 'Verified', 'verify_commit', 'verify_sync'),
        'atproto_repo.writer': ('CommitDiff', 'CreateRecord', 'DeleteRecord', 'RepoWriter', 'UpdateRecord', 'Write'),
    },
)

__all__ = [
    'CommitDiff',
    'CreateRecord',
    'DeleteRecord',
    'MutableTree',
    'Policy',
    'RecordProof',
    'RepoCommit',
    'RepoWriter',
    'UpdateRecord',
    'Verified',
    'Write',
    'verify_commit',
    'verify_record_proof',
    'verify_sync',
]
