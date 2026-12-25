"""Following repositories: their verified state, their changes, and recovery from gaps."""

import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_repo.sync.events import AccountEvent, IdentityEvent, RecordEvent, RepoEvent
    from atproto_repo.sync.redis import AsyncRedisSyncState, RedisSyncState
    from atproto_repo.sync.sqlite import SQLiteSyncState
    from atproto_repo.sync.state import AsyncSyncStateStore, MemorySyncState, Reason, RepoState, SyncStateStore
    from atproto_repo.sync.stats import TrackerStats
    from atproto_repo.sync.tracker import AsyncRepoTracker, RepoTracker

__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_repo.sync.events': ('AccountEvent', 'IdentityEvent', 'RecordEvent', 'RepoEvent'),
        'atproto_repo.sync.redis': ('AsyncRedisSyncState', 'RedisSyncState'),
        'atproto_repo.sync.sqlite': ('SQLiteSyncState',),
        'atproto_repo.sync.state': ('AsyncSyncStateStore', 'MemorySyncState', 'Reason', 'RepoState', 'SyncStateStore'),
        'atproto_repo.sync.stats': ('TrackerStats',),
        'atproto_repo.sync.tracker': ('AsyncRepoTracker', 'RepoTracker'),
    },
)

__all__ = [
    'AccountEvent',
    'AsyncRedisSyncState',
    'AsyncRepoTracker',
    'AsyncSyncStateStore',
    'IdentityEvent',
    'MemorySyncState',
    'Reason',
    'RecordEvent',
    'RedisSyncState',
    'RepoEvent',
    'RepoState',
    'RepoTracker',
    'SQLiteSyncState',
    'SyncStateStore',
    'TrackerStats',
]
