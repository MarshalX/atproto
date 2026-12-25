---
description: "Test Bluesky bots, firehose consumers and XRPC servers in Python without a network: a PDS in memory, accounts, expired sessions and events."
seo_title: "Test Bluesky bots in Python without a network"
---

# Testing without a network

`atproto_testing` contains a PDS that lives in the memory of your test. Bots, scripts and firehose consumers run against it with the clients you already use, and no request leaves the process.

To test a server of your own, see [Building a server](server.md#testing).

## Test a bot

`MemoryPds` creates accounts, and `client()` returns a normal `Client` that is connected to it:

```python
import pytest
from atproto import Client, models
from atproto_testing import MemoryPds


def reply_to(client: Client, uri: str, text: str) -> str:
    post = client.app.bsky.feed.post.get(*uri[len('at://') :].split('/')[::2])
    ref = models.ComAtprotoRepoStrongRef.Main(uri=post.uri, cid=post.cid)
    return client.send_post(text, reply_to=models.AppBskyFeedPost.ReplyRef(root=ref, parent=ref)).uri


@pytest.fixture
def pds() -> MemoryPds:
    return MemoryPds()


def test_reply(pds: MemoryPds) -> None:
    alice = pds.create_account('alice.test')
    client = pds.client()
    client.login(alice.handle, alice.password)

    post = client.send_post('Hello')
    reply_to(client, post.uri, 'Hi')

    records = client.app.bsky.feed.post.list(alice.did).records
    assert sorted(record.text for record in records.values()) == ['Hello', 'Hi']
```

The PDS answers with the status codes and error names of the reference implementation, such as `InvalidSwap` or `RecordNotFound`. Records are validated too.

## Asynchronous code

`async_client()` returns an `AsyncClient`. Both kinds of clients can use one PDS at the same time:

```python
import asyncio


def test_async_client() -> None:
    async def like_own_post(pds: MemoryPds) -> None:
        alice = pds.create_account('alice.test')
        client = pds.async_client()
        await client.login(alice.handle, alice.password)

        post = await client.send_post('Hello')
        like = await client.like(post.uri, post.cid)
        assert await client.unlike(like.uri)

    asyncio.run(like_own_post(MemoryPds()))
```

## Expired sessions

The lifetime of tokens is an argument and an attribute. A client refreshes a session shortly before its access token expires, so a short lifetime makes it refresh on the next request:

```python
from atproto import SessionEvent


def test_new_session_is_saved() -> None:
    pds = MemoryPds(access_lifetime=60)
    alice = pds.create_account('alice.test')
    events = []

    client = pds.client()
    client.on_session_change(lambda event, session: events.append(event))
    client.login(alice.handle, alice.password)
    client.send_post('Hello')

    assert SessionEvent.REFRESH in events
```

A negative lifetime creates tokens that have already expired.

## Records of your own

Without a lexicon, the PDS stores records of unknown types unchecked, with `validationStatus` set to `unknown`. Pass your lexicons to have them validated:

```python
from atproto_client.exceptions import BadRequestError
from atproto_lexicon.parser import lexicon_parse

NOTE = lexicon_parse(
    {
        'lexicon': 1,
        'id': 'com.example.note',
        'defs': {
            'main': {
                'type': 'record',
                'key': 'tid',
                'record': {'type': 'object', 'required': ['text'], 'properties': {'text': {'type': 'string'}}},
            }
        },
    }
)


def test_note_needs_text() -> None:
    pds = MemoryPds(lexicons=[NOTE])
    alice = pds.create_account('alice.test')
    client = pds.client()
    client.login(alice.handle, alice.password)

    with pytest.raises(BadRequestError, match='record/text'):
        client.com.atproto.repo.create_record({'repo': alice.did, 'collection': 'com.example.note', 'record': {}})
```

## Firehose consumers and other programs

`serve()` opens a real socket until the end of the block, for programs that connect on their own. It needs `uvicorn`. `plc_url` is a PLC directory that knows the accounts, so signatures can be verified:

```python
from atproto import IdResolver
from atproto_indexer import Indexer, VerifiedFirehose
from atproto_repo.sync import RepoTracker


def test_indexer() -> None:
    pds = MemoryPds()
    alice = pds.create_account('alice.test')
    texts = []

    with pds.serve() as url:
        client = Client(url)
        client.login(alice.handle, alice.password)
        client.send_post('Hello')

        tracker = RepoTracker(resolver=IdResolver(plc_url=pds.plc_url), policy='strict', allow_http=True)
        firehose = VerifiedFirehose(tracker=tracker, base_uri=url.replace('http', 'ws') + '/xrpc', start=0)
        indexer = Indexer(firehose)

        @indexer.on(models.AppBskyFeedPost)
        def save_post(event) -> None:
            texts.append(event.record.text)
            indexer.stop()

        indexer.run()

    assert texts == ['Hello']
```

To read the events without a socket, pass `pds.server` to `subscribe`:

```python
from atproto_testing import subscribe


def test_events() -> None:
    async def read_first_event(pds: MemoryPds) -> None:
        stream = subscribe(pds.server, models.ComAtprotoSyncSubscribeRepos, {'cursor': 0})
        event = await stream.__anext__()
        await stream.aclose()
        assert event.handle == 'alice.test'

    pds = MemoryPds()
    pds.create_account('alice.test')
    asyncio.run(read_first_event(pds))
```

## Changes of accounts

A consumer has to react when an account changes its handle or disappears. These methods do it and send the events of a real PDS:

```python
def test_events_of_an_account() -> None:
    async def read_events(pds: MemoryPds, count: int) -> list:
        stream = subscribe(pds.server, models.ComAtprotoSyncSubscribeRepos, {'cursor': 4})
        events = [await stream.__anext__() for _ in range(count)]
        await stream.aclose()
        return events

    pds = MemoryPds()
    alice = pds.create_account('alice.test')  # sends the first four events
    pds.update_handle(alice, 'alice.example.com')
    pds.set_status(alice, 'takendown')
    pds.delete_account(alice)

    renamed, taken_down, deleted = asyncio.run(read_events(pds, 3))
    assert renamed.handle == 'alice.example.com'
    assert (taken_down.active, taken_down.status) == (False, 'takendown')
    assert deleted.status == 'deleted'
```

`set_status(alice, 'deactivated')` and `set_status(alice, None)` are what `deactivateAccount` and `activateAccount` do.

## Your server together with a PDS

`account.identity` signs calls to a server under test, and `pds.identities` resolves the accounts for it. Pass `identities=` to share one collection between several servers:

```python
from atproto_server import Context, XrpcServer
from atproto_server.auth import ServiceAuth, ServiceCredentials
from atproto_testing import test_client


def test_server_knows_the_account() -> None:
    pds = MemoryPds()
    alice = pds.create_account('alice.test')
    server = XrpcServer()
    auth = ServiceAuth('did:web:feed.example.com', resolver=pds.identities.resolver)

    @server.query(models.AppBskyActorGetPreferences, auth=auth)
    def get_preferences(ctx: Context[ServiceCredentials]) -> models.AppBskyActorGetPreferences.Response:
        assert ctx.auth.did == alice.did
        return models.AppBskyActorGetPreferences.Response(preferences=[])

    assert test_client(server, as_=alice.identity).app.bsky.actor.get_preferences().preferences == []
```

The token names the bare DID if the service accepts it, and otherwise the DID with the ID of the service. So a passing test does not prove that the service accepts calls through a PDS, which names [only the DID](server.md#authentication).

## Limits

:::{warning}
The PDS is built from the same code as the SDK. If the SDK misreads the protocol, the PDS misreads it in the same way, and the test passes. It proves that your code works, not that it is interoperable. Test that against a real PDS.
:::

Not included:

- There is no AppView. Of the `app.bsky` methods only `getProfile` works, for accounts of this PDS, so there are no timelines, threads, notifications or search.
- There are no app passwords, OAuth, email, invites, rate limits, spaces or migration of accounts. `createSession` ignores `allowTakendown`.
- The PLC directory is read-only and has no log of operations.
- Everything is lost with the object, and only the last 10,000 events are kept.

Different from the reference PDS on purpose:

- When one `applyWrites` writes the same record several times, its `#commit` event has one operation with the outcome, or none if nothing changed. The reference PDS lists every write.
- Records of all types that the SDK knows are validated, also those that the reference PDS reports as `unknown`. Only lexicons that you pass check the format of the record key.
- `putRecord` refuses the old form of blobs in a profile instead of converting it.
- The type of a blob is recognized for PNG, JPEG, GIF, WebP, PDF, MP4, QuickTime, HEIC, AVIF and M4A. Any other has the type from the request.
- `create_account()` and `update_handle()` accept any handle. The methods of the protocol accept handles under `.test` only, and do not know reserved names, offensive words or disposable email addresses.
- Events of a deleted account stay in the log.
- The CAR file of `getBlocks` names the current commit as its root, where the reference PDS names none.
