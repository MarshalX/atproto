---
description: "Follow AT Protocol repositories in Python: verify every commit of the firehose, detect gaps, and download a repository again when needed."
---

# Following repositories

A tracker turns events of a firehose into verified changes of records. It remembers the state of every repository, notices gaps, and fetches a repository again to close them.

[The indexer](../atproto_indexer/index.md) has a tracker inside. Use one yourself when you read events in a way of your own.

## Trackers

```{eval-rst}
.. py:module:: atproto_repo.sync

.. autoclass:: RepoTracker
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: AsyncRepoTracker
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: TrackerStats
   :members:
   :inherited-members:
   :show-inheritance:
```

## Changes

```{eval-rst}
.. currentmodule:: atproto_repo.sync

.. autoclass:: RecordEvent
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: IdentityEvent
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: AccountEvent
   :members:
   :inherited-members:
   :show-inheritance:
```

```{eval-rst}
.. py:type:: RepoEvent

   :class:`RecordEvent`, :class:`IdentityEvent` or :class:`AccountEvent`.
```

## State

`RedisSyncState` and `AsyncRedisSyncState` need the `redis` extra: `pip install "atproto[redis]"`.

```{eval-rst}
.. currentmodule:: atproto_repo.sync

.. autoclass:: RepoState
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: SyncStateStore
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: AsyncSyncStateStore
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: MemorySyncState
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: SQLiteSyncState
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: RedisSyncState
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: AsyncRedisSyncState
   :members:
   :inherited-members:
   :show-inheritance:
```

```{eval-rst}
.. py:type:: Reason

   Why a repository waits to be synchronized:

   - ``'backfill'``: it is seen for the first time
   - ``'gap'``: events are missing
   - ``'key'``: its DID document could not be looked up
   - ``'host'``: its host failed
   - ``'too_large'``: it is over the size limit
   - ``'invalid'``: what the host sent failed verification
   - ``'status'``: its account was inactive and has a new commit, so its host is asked for the status
```
