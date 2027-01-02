---
description: "Read Jetstream in Python: every Bluesky event as JSON, filters by collection and account, cursors, reconnects, compression, and replay of the archive."
seo_title: "Bluesky Jetstream client for Python"
---

# Jetstream

[Jetstream](https://github.com/bluesky-social/jetstream) is a streaming service for the AT Protocol network. Unlike the [firehose](firehose.md), it delivers records as plain JSON, filters server-side, and needs no CAR or DAG-CBOR decoding. The public service is documented at [bsky.network/docs/jetstream](https://bsky.network/docs/jetstream).

:::{note}
Only the Jetstream v2 wire is supported. The legacy v1 hosts (`jetstream1.*`, `jetstream2.*`) speak a different, frozen protocol and will not work with this client.
:::

:::{note}
Jetstream carries no repository signatures or MST proofs, so its data cannot be cryptographically verified. Use [FirehoseSubscribeReposClient](#atproto_firehose.FirehoseSubscribeReposClient) when verifiability matters.
:::

## Client or indexer?

The client on this page gives you every event as it arrives. Storing the cursor and handling failures are up to you. An [indexer](indexer.md) is built on top of it: you register a function for each type of record, and the indexer keeps the events of one account in order, calls failed functions again and stores the position.

| You want to | Use |
|---|---|
| Build a feed, a bot or a search over posts | [Indexer](#atproto_indexer.Indexer) with [JetstreamSource](#atproto_indexer.JetstreamSource) |
| Follow some thousand accounts and check their signatures | `Indexer` with [VerifiedFirehose](#atproto_indexer.VerifiedFirehose) |
| Have a complete and verified copy of many repositories | `Indexer` with [TapSource](#atproto_indexer.TapSource), which reads from Tap, a separate program that you run |
| Count events, replay the archive, or process events in your own way | [JetstreamClient](#atproto_jetstream.JetstreamClient), described on this page |

Your functions stay the same when you change the source. [Choose a source](indexer.md#choose-a-source) compares the three in detail.

## Subscribing

Both clients are present in two variants: sync and async. You write a callback; the client calls it for every event.

```{literalinclude} ../../../examples/jetstream/sub_events.py
:language: python
:caption: examples/jetstream/sub_events.py
```

The record arrives as JSON, so no CAR or DAG-CBOR decoding is needed. A commit's `record` is already a model; a record that does not conform to its lexicon falls back to `DotDict`.

## Filtering

Filters are applied by the server, so you receive only what you asked for:

::::{tab-set}
:::{tab-item} Sync
```{literalinclude} ../../../examples/jetstream/process_posts.py
:language: python
:caption: examples/jetstream/process_posts.py
```
:::
:::{tab-item} Async
```{literalinclude} ../../../examples/jetstream/process_posts_async.py
:language: python
:caption: examples/jetstream/process_posts_async.py
```
:::
::::

The three filters are independent and combined with AND. Each matches everything when omitted:

- `kinds`: `commit`, `identity`, `account`, `sync`.
- `dids`: repositories to receive events for. Applies to every kind.
- `collections`: NSIDs or `<prefix>.*` patterns.

:::{warning}
`collections` constrains **commit events only**. Identity, account, and sync events are delivered regardless of it, because they are the only signals telling you an account was deactivated or deleted. Pass `kinds=['commit']` to get a commits-only stream.
:::

## Cursor and reconnects

The cursor is tracked for you. Reconnects resume from the last delivered event, and events the server replays are dropped before reaching your callback.

Persist [cursor](#atproto_jetstream.JetstreamClient.cursor) to resume across restarts:

```{literalinclude} ../../../examples/jetstream/resume_from_cursor.py
:language: python
:caption: examples/jetstream/resume_from_cursor.py
```

:::{note}
Cursors are instance-local and are not portable between servers or between Jetstream versions.
:::

:::{warning}
A public host can have several servers behind it, and they may number their events differently. If a reconnect, or the switch of [replay](#atproto_jetstream.JetstreamClient.replay) from the archive to the live tail, reaches another server, events can be missed. [JetstreamSource](#atproto_indexer.JetstreamSource) of the [indexer](indexer.md) avoids this: without an `api_key`, it stores a time instead of a number.
:::

## Compression

Frames are compressed by default using Jetstream's dict-zstd scheme, which cuts bandwidth by roughly 60%. The client fetches the server's dictionary over HTTPS once at startup, negotiates it on the websocket, and decompresses each frame transparently. Your callback sees the same models either way.

```python
client = JetstreamClient()
print(client.compressed)  # False until the first connection negotiates it
```

Compression is best-effort and never fatal. If the dictionary cannot be fetched, or the server rotates it and the new one cannot be obtained, the client falls back to an uncompressed stream and keeps running. Check [compressed](#atproto_jetstream.JetstreamClient.compressed) to see what the current connection negotiated.

Pass `compress=False` to disable it:

```python
client = JetstreamClient(compress=False)
```

:::{note}
Decompression costs roughly 2 microseconds per frame, about 12% of the time spent turning a frame into a model.
:::

On Python 3.14+, the SDK decompresses with the standard library `compression.zstd` module unless the `zstandard` package is installed. `zstandard` makes the whole frame-to-model path about 4% faster and archive replay about the same. It is installed by default on older Pythons. To use it on 3.14+, install the extra:

```bash
pip install "atproto[zstd]"
```

## Archive replay

Jetstream keeps the whole network's history and can replay it. Pass an `api_key` and use [snapshot](#atproto_jetstream.JetstreamClient.snapshot) for the sealed archive:

::::{tab-set}
:::{tab-item} Sync
```{literalinclude} ../../../examples/jetstream/backfill_snapshot.py
:language: python
:caption: examples/jetstream/backfill_snapshot.py
```
:::
:::{tab-item} Async
```{literalinclude} ../../../examples/jetstream/backfill_async.py
:language: python
:caption: examples/jetstream/backfill_async.py
```
:::
::::

Or [replay](#atproto_jetstream.JetstreamClient.replay) to sweep the archive and continue into the live tail of the same server without a gap:

```{literalinclude} ../../../examples/jetstream/backfill_then_live.py
:language: python
:caption: examples/jetstream/backfill_then_live.py
```

Both yield the same models the live tail delivers, so a consumer cannot tell whether an event came from a segment or the socket. The async client mirrors this with `async for`.

Record CIDs are not stored in the archive; the client derives each one from the record's CBOR, matching what the PDS reports.

:::{note}
Get a key at [bsky.network/account](https://bsky.network/account). It is **not** an AT Protocol credential: a PDS session token and a `com.atproto.server.getServiceAuth` token are both rejected. The key is used only for the archive, never on the websocket, and a self-hosted Jetstream needs none.
:::

## Metering

:::{warning}
The archive is **metered in bytes downloaded**, not requests. The whole network is roughly 1.85 TB. Check [bytes_downloaded](#atproto_jetstream.JetstreamClient.bytes_downloaded) to see what a sweep cost.
:::

What a filter costs depends on how *selective* it is, not on whether one is set. Every filter is sent to the planner, but segments carry per-DID bloom filters, so `dids` prunes hard while a popular collection appears in nearly every block and prunes almost nothing. Planning the whole archive:

| filter                               | segments matched | blocks    |
| ------------------------------------ | ---------------- | --------- |
| `dids=['did:plc:...']`               | 1 of 7,075       | 1         |
| `collections=['app.bsky.feed.post']` | 7,075 of 7,075   | 5,363,406 |

To follow a busy collection, resume from a stored cursor rather than sweeping from `after_seq=0`.

The client honours the plan's download mode, so a sparse filter fetches individual blocks rather than whole 261 MB segments, and whole segments are read in HTTP `Range` slices so they never land in memory at once. If the quota is exhausted the server replies `429` with `Retry-After`, and the client waits it out rather than retrying blindly.

More code examples: <https://github.com/MarshalX/atproto/tree/main/examples/jetstream>
