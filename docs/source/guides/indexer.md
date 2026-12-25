---
description: "Index Bluesky and AT Protocol records with Python: handlers for creates, updates and deletes from Jetstream, a verified firehose or Tap, with retries and saved positions."
seo_title: "Build a Bluesky indexer in Python"
---

# Building an indexer

An indexer keeps your own database in step with the network: it calls your functions for every record that is created, updated or deleted, and for every account that changes. Feed generators, search engines, bots and app views are built on one.

You can read a [stream](firehose.md) yourself. What the indexer adds is what makes such a program correct: the events of one account stay in order, failed functions are called again, nothing is lost when the process stops, and invalid records do not reach your code.

## The first indexer

```python
import sqlite3
from contextlib import closing

from atproto import models
from atproto_indexer import AccountEvent, DeleteEvent, Indexer, RecordEvent, VerifiedFirehose
from atproto_repo.sync import SQLiteSyncState

FOLLOWED = {'did:plc:kvwvcn5iqfooopmyzvb4qzba'}

indexer = Indexer(VerifiedFirehose(SQLiteSyncState('sync.db'), dids=FOLLOWED))


def connect() -> sqlite3.Connection:
    return sqlite3.connect('posts.db', timeout=30)


with closing(connect()) as db, db:
    db.execute('CREATE TABLE IF NOT EXISTS posts (uri TEXT PRIMARY KEY, did TEXT, text TEXT)')


@indexer.on(models.AppBskyFeedPost)
def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
    with closing(connect()) as db, db:
        db.execute('INSERT OR REPLACE INTO posts VALUES (?, ?, ?)', (event.uri, event.did, event.record.text))


@indexer.on_delete(models.AppBskyFeedPost)
def drop_post(event: DeleteEvent) -> None:
    with closing(connect()) as db, db:
        db.execute('DELETE FROM posts WHERE uri = ?', (event.uri,))


@indexer.on_account
def drop_account(event: AccountEvent) -> None:
    if event.status == 'deleted':
        with closing(connect()) as db, db:
            db.execute('DELETE FROM posts WHERE did = ?', (event.did,))
```

Save it as `posts.py` and run it:

```bash
atp indexer run posts:indexer
```

Ctrl+C stops it after the functions that are running. The next start continues at the same place.

Handle deleted accounts, as above: the network sends one event for the account and none for its records.

[Indexer](#atproto_indexer.Indexer) calls functions in threads. [AsyncIndexer](#atproto_indexer.AsyncIndexer) has the same methods for `async def` functions.

## Choose a source

| | [VerifiedFirehose](#atproto_indexer.VerifiedFirehose) | [TapSource](#atproto_indexer.TapSource) | [JetstreamSource](#atproto_indexer.JetstreamSource) |
|---|---|---|---|
| Who checks signatures | your process | Tap | nobody: you trust the server |
| Missed events | the repository is fetched again | the repository is fetched again | are lost if you are away for longer than the server keeps them |
| Records from before the start | with `on_unknown='backfill'` | yes | only with the archive |
| You run besides it | nothing | [Tap](https://github.com/bluesky-social/indigo/tree/main/cmd/tap) | nothing |
| Good for | some thousand accounts | everything, or all of one collection | a quick start, counters, bots |

Start with `VerifiedFirehose` if you follow a known set of accounts, and with `JetstreamSource` if a lost or forged event does no harm. Take `TapSource` when you need a complete and verified copy of many repositories. Your functions stay the same when you change the source, but the position does not carry over: the new source starts at its own.

### Verified firehose

Every event is checked against the signature of its account and against the previous state of its repository. When something is missing, the repository is fetched from its host, and your functions get the difference. Such events have `event.live` set to `False`, so that you can store old records without sending notifications for them.

An account is followed from its first event on. To get the older records too, give the source a tracker that fetches unknown repositories first. The accounts in `dids` are then fetched at the start, and those that you add to it while the indexer runs within some seconds:

```python
from atproto_indexer import AsyncIndexer, VerifiedFirehose
from atproto_repo.sync import AsyncRepoTracker, SQLiteSyncState

tracker = AsyncRepoTracker(SQLiteSyncState('sync.db'), on_unknown='backfill')
indexer = AsyncIndexer(VerifiedFirehose(tracker=tracker, dids={'did:plc:kvwvcn5iqfooopmyzvb4qzba'}))


async def report() -> None:
    print(await tracker.count_waiting())  # {'gap': 2, 'host': 1}
```

[count_waiting](#atproto_repo.sync.AsyncRepoTracker.count_waiting) tells how many repositories are not up to date, and why. They are tried again by themselves, less and less often. A number of `gap` that only grows means that the process can not keep up, and `too_large` that a repository is over the limit of the tracker. The default of 128 MB is enough for some 200,000 records. Raise `max_repo_size` to follow the accounts that post the most: reading a repository takes about four times its size in memory.

### Tap

Tap is a separate program that verifies the network and fetches repositories. Start it with a password, and tell it once which accounts to follow:

```python
from atproto_indexer import Indexer, TapSource

source = TapSource('http://localhost:2480', password='my-password')
source.add_repos(['did:plc:kvwvcn5iqfooopmyzvb4qzba'])

indexer = Indexer(source)
```

It sends the whole repository of each account first and then what changes. Without accounts it sends nothing, unless its settings choose them: `--signal-collection` for every account with a record of one collection, `--full-network` for all.

Tap keeps an event until your functions are done with it, so there is no position to store. Do not start it with `--disable-acks`, which loses the events that are being handled when your process stops.

### Jetstream

```python
from atproto_indexer import Indexer, JetstreamSource
from atproto_repo.sync import SQLiteSyncState

indexer = Indexer(JetstreamSource(SQLiteSyncState('cursor.db')))
```

The server sends only the collections that have functions, which makes this the cheapest source. All new posts of the network take a few percent of a CPU core.

When a server imports an account, its old records come as `create` events too, sometimes millions of them in an hour. Check `created_at` if your app needs only new records.

The public servers keep events for 36 hours. If your process was away for longer, it goes on with the oldest event there is, and the log has a warning. With an `api_key` the missing events are read from the archive instead.

The position is a time, because the servers behind one address number their events differently. After a restart, and sometimes after a lost connection, the last 10 seconds come again. They come in their order and in full, so a deleted record does not stay.

## Write functions that may be called twice

Every event is handled *at least* once. It comes again when the process dies after your function and before the position is stored, when another function for the same event fails, and after a restart or a lost connection with Jetstream. So write each function in a way that a second call changes nothing:

- Insert or replace by `event.uri`. Never only insert.
- Do not count with `likes = likes + 1`. Store each like under its URI and count the rows.
- Deleting something that is not there is fine.
- Put a job with the URI as its key into your queue, or remember what you have sent, before you send an email.

Events of one account come in order, one at a time. Those of different accounts run at the same time, up to `concurrency`. So a like may come before the post that it is for.

## The position

`VerifiedFirehose` and `JetstreamSource` store their position in the `state` that you pass. It moves only past events that are completely handled, so nothing is skipped after a crash. Without a `state` each start begins with the live stream.

Use `SQLiteSyncState` on one machine with a disk that survives restarts, and `RedisSyncState` or `AsyncRedisSyncState` if there is none. Delete the state to start over.

A relay keeps events for some days at most. After a longer stop, `VerifiedFirehose` notices the gap of a repository at its next event and fetches it.

## When a function fails

An exception is retried three times, after 1, 2 and 4 seconds. Then the indexer stops with [HandlerError](#atproto_indexer.exceptions.HandlerError), because going on would lose the event. The command exits with an error, and the event comes again after the restart. That is right for a database that is down.

If one bad record must not stop everything, skip it:

```python
from atproto_indexer import Indexer, VerifiedFirehose
from atproto_repo.sync import SQLiteSyncState

indexer = Indexer(VerifiedFirehose(SQLiteSyncState('sync.db')), on_failure='skip', max_retries=5)


def report() -> None:
    print(indexer.stats.skipped, 'events are lost')
```

A skipped event is logged with its error and is not repeated. Watch the counter: with `skip`, a database that is down loses everything that arrives in the meantime.

While functions are slow, the indexer reads at most `max_pending` events ahead and then lets the source wait.

## Invalid records

Anyone can write anything into their repository. What is checked depends on how you register the function.

**With a model**, such as `models.AppBskyFeedPost`, a record is validated strictly. Your function gets only valid ones.

:::{warning}
**With an NSID**, records are not checked. Your function gets a dictionary with whatever the author wrote: fields may be missing, have other types or be huge.
:::

Pass a `validator` to have them checked against their lexicon:

```python
import typing as t

from atproto_indexer import Indexer, InvalidRecord, RecordEvent, VerifiedFirehose
from atproto_lexicon.catalog import LexiconCatalog

indexer = Indexer(VerifiedFirehose(), validator=LexiconCatalog())


@indexer.on('com.example.note')
def save_note(event: RecordEvent[t.Dict[str, t.Any]]) -> None:
    print(event.uri, event.record['text'])


@indexer.on_invalid
def note_invalid(event: InvalidRecord) -> None:
    print(event.uri, event.error)
```

The catalog looks lexicons up on the network and keeps them in about 32 MiB of memory, the least recently used ones are dropped first. Pass a [store](../atproto_lexicon/stores.rst) to keep them over a restart. If it can not find one, that counts as a failure of the function and not as an invalid record. For lexicons of your own, [generate models](../cli/custom-lexicons.md) or pass a `LexiconValidator` with them.

An update can make a valid record invalid. `on_invalid` is the place to delete the old version from your database. `event.record` is `None` if Tap or Jetstream could not decode the record.

## Run it in production

Run **one** indexer for each deployment, as a process of its own next to your web workers:

```bash
atp indexer run posts:indexer
```

Two that share a state do the work twice and move the position of each other. Tap serves one connection at a time. Let your process manager start it again when it exits, and give it a little more than the 30 seconds of `stop_timeout` to end.

A server with a single process can run an `AsyncIndexer` itself:

```python
import asyncio
import logging
import signal
import typing as t

from atproto_indexer import AsyncIndexer, JetstreamSource
from atproto_repo.sync import SQLiteSyncState
from atproto_server import AsyncXrpcServer

server = AsyncXrpcServer()
indexer = AsyncIndexer(JetstreamSource(SQLiteSyncState('cursor.db')))


def stop_server(task: 'asyncio.Task[None]') -> None:
    if not task.cancelled() and task.exception() is not None:
        logging.critical('The indexer failed', exc_info=task.exception())
        signal.raise_signal(signal.SIGTERM)


@server.lifespan
async def run_indexer() -> t.AsyncIterator[None]:
    task = asyncio.create_task(indexer.run())
    task.add_done_callback(stop_server)
    yield
    indexer.stop()
    await asyncio.wait([task])
```

When a function fails for good, `run()` ends with an exception. Without `stop_server` nobody would notice: the server would go on without an indexer. The process manager has to start the process again after SIGTERM too, such as `Restart=always` of systemd.

## Speed

- `VerifiedFirehose` uses one CPU core, which verifies some hundreds of events in a second. All of the network is more than that at busy hours. Follow a part of it with `dids`, or use another source.
- Each event is verified whatever its collection, so fewer functions do not make it faster.
- Validating a record and calling your function costs less than a millisecond. In most indexers the database is the limit: write to it with more `concurrency`, not with several indexers.
- In an `AsyncIndexer`, a function that computes for long stops everything else, the connection included. Move such work to a thread.
