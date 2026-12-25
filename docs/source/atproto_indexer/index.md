---
description: "Reference of the Python indexer of AT Protocol records: Indexer, its events, and the sources JetstreamSource, VerifiedFirehose and TapSource."
---

# Indexer

Calls your functions for the records and accounts of the network. It keeps the events of one account in order, retries functions that fail, and remembers its position between runs. See [Building an indexer](../guides/indexer.md).

```python
from atproto import models
from atproto_indexer import DeleteEvent, Indexer, RecordEvent, VerifiedFirehose
from atproto_repo.sync import SQLiteSyncState

indexer = Indexer(VerifiedFirehose(SQLiteSyncState('sync.db'), dids={'did:plc:kvwvcn5iqfooopmyzvb4qzba'}))


@indexer.on(models.AppBskyFeedPost)
def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
    print(event.uri, event.record.text)


@indexer.on_delete(models.AppBskyFeedPost)
def drop_post(event: DeleteEvent) -> None:
    print(event.uri, 'is gone')
```

Run it as a process of its own with `atp indexer run module:indexer`.

## Indexers

```{eval-rst}
.. py:module:: atproto_indexer

.. autoclass:: Indexer
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: AsyncIndexer
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: IndexerStats
   :members:
   :inherited-members:
   :show-inheritance:
```

## Sources

```{eval-rst}
.. currentmodule:: atproto_indexer

.. autoclass:: VerifiedFirehose
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: TapSource
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: JetstreamSource
   :members:
   :inherited-members:
   :show-inheritance:
```

## Events

```{eval-rst}
.. currentmodule:: atproto_indexer

.. autoclass:: RecordEvent
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: DeleteEvent
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: InvalidRecord
   :members:
   :inherited-members:
   :show-inheritance:
```

Handlers of `on_identity` and `on_account` get the [IdentityEvent](#atproto_repo.sync.IdentityEvent) and the [AccountEvent](#atproto_repo.sync.AccountEvent) of a tracker.

Exceptions are on [a page with those of all other packages](../exceptions.rst).
