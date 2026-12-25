---
description: "Build a Bluesky labeler in Python: sign and serve labels, stream them to subscribers, receive moderation reports, and declare the service in the DID document."
seo_title: "Build a Bluesky labeler in Python"
---

# Building a labeler

A labeler is a service that publishes *labels*: short signed statements about accounts and records, such as "this post is spam". People who subscribe to your labeler see its labels in their app, and can send you reports.

To read labels of other labelers, see [Proxies and labelers](proxies-and-labelers.md).

## Serve labels

Labels are signed with a key of your own. Create it once and keep it secret:

```python
import json

from atproto_crypto.jwk import generate_p256_jwk

print(json.dumps(generate_p256_jwk()))
```

The labeler reads it from the environment:

```python
import json
import os

from atproto_crypto.jwk import load_private_jwk
from atproto_server import AsyncXrpcServer
from atproto_server.labels import AsyncLabeler, SQLiteLabelStore

DID = 'did:plc:abc'

labeler = AsyncLabeler(DID, load_private_jwk(json.loads(os.environ['LABELER_KEY'])), SQLiteLabelStore('labels.db'))

server = AsyncXrpcServer()
server.include(labeler)

app = server.asgi()  # uvicorn module:app
```

That is a complete labeler. It answers two public methods:

`/xrpc/com.atproto.label.subscribeLabels`
: The stream that Bluesky reads. It starts from the cursor of the reader and then sends new labels as they appear.

`/xrpc/com.atproto.label.queryLabels`
: Looks labels up by URI or by the beginning of a URI, such as `at://did:plc:abc/*`.

Bluesky has to reach the service over HTTPS.

## Label something

[create](#atproto_server.labels.AsyncLabeler.create) signs a label, stores it and sends it to the readers. The subject is the AT URI of a record or the DID of an account:

```python
from datetime import datetime, timedelta, timezone


async def moderate() -> None:
    await labeler.create('at://did:plc:bob/app.bsky.feed.post/3kaaaaaaaaa22', 'spam')

    in_a_week = datetime.now(timezone.utc) + timedelta(days=7)
    await labeler.create('did:plc:bob', 'spam', expires_at=in_a_week)
```

A label of a record applies to all its versions. Pass `cid=` to label only one.

[negate](#atproto_server.labels.AsyncLabeler.negate) takes a label back:

```python
async def forgive() -> None:
    await labeler.negate('did:plc:bob', 'spam')
```

A label is never deleted, because readers would not notice. The negation replaces it and is sent instead, so the store holds one label for each subject and value. `queryLabels` returns negated and expired labels too: check `neg` and `exp`.

## Receive reports

People can report content to your labeler from the app. Store the report and return its number:

```python
from atproto import models
from atproto_server import Context
from atproto_server.auth import ServiceCredentials
from atproto_server.exceptions import InvalidRequestError


@labeler.create_report
async def save_report(data: models.ComAtprotoModerationCreateReport.Data, ctx: Context[ServiceCredentials]) -> int:
    if not isinstance(data.subject, models.ComAtprotoRepoStrongRef.Main):
        raise InvalidRequestError('Only records can be reported')

    return await add_to_queue(reporter=ctx.auth.did, uri=data.subject.uri, reason=data.reason)
```

`add_to_queue` is yours. The reporter is authenticated: the request carries a token that is signed with the key of their account. Register the handler before `server.include(labeler)`.

Without a handler, reports are answered with "not implemented".

## Tell the network about it

### Update the DID document

Others find your service and check your signatures with the DID document of the labeler. It needs a service `#atproto_labeler` and a key `#atproto_label`.

A labeler is normally an account with a `did:plc`. Create one for it, then add both entries. The server of the account signs the change after it sends you a code by email:

```python
from atproto import Client

client = Client()
client.login('labeler.example.com', 'my-password')  # an app password is not enough

credentials = client.com.atproto.identity.get_recommended_did_credentials()
client.com.atproto.identity.request_plc_operation_signature()

signed = client.com.atproto.identity.sign_plc_operation(
    {
        'token': input('Code from the email: '),
        'verification_methods': {**credentials.verification_methods.to_dict(), 'atproto_label': labeler.did_key},
        'services': {
            **credentials.services.to_dict(),
            'atproto_labeler': {'type': 'AtprotoLabeler', 'endpoint': 'https://labeler.example.com'},
        },
    }
)
client.com.atproto.identity.submit_plc_operation({'operation': signed.operation})
```

We recommend a `did:plc`. A `did:web` needs more than the labeler can serve: the record of the next step lives in a repository, so the DID must also be an account on a PDS. The document at `/.well-known/did.json` has only the entries of the labeler, not the PDS (`#atproto_pds`) and the signing key (`#atproto`) of that account. Pass `did_document=False` and [describe everything yourself](feed-generator.md#host-more-under-the-same-did). The key of the labels is `labeler.did_key`.

### Declare the labels

The app shows your labeler once its account has an `app.bsky.labeler.service` record. It lists the values that you use and says what they mean:

```python
from atproto import models

client.com.atproto.repo.put_record(
    models.ComAtprotoRepoPutRecord.Data(
        repo=client.me.did,
        collection=models.ids.AppBskyLabelerService,
        rkey='self',
        record=models.AppBskyLabelerService.Record(
            created_at=client.get_current_time_iso(),
            policies=models.AppBskyLabelerDefs.LabelerPolicies(
                label_values=['spam'],
                label_value_definitions=[
                    models.ComAtprotoLabelDefs.LabelValueDefinition(
                        identifier='spam',
                        severity='alert',
                        blurs='content',
                        locales=[
                            models.ComAtprotoLabelDefs.LabelValueDefinitionStrings(
                                lang='en', name='Spam', description='Unwanted advertising'
                            )
                        ],
                    )
                ],
            ),
        ),
    )
)
```

## Check a label

[verify_label](#atproto_server.labels.verify_label) checks the signature of a label from any labeler. It takes the DID document of the labeler:

```python
from atproto import IdResolver, models
from atproto_server.labels import verify_label

resolver = IdResolver()


def is_authentic(label: models.ComAtprotoLabelDefs.Label) -> bool:
    document = resolver.did.resolve(label.src)
    return document is not None and verify_label(label, document)
```

## Run it

### Several processes

Processes on one machine can share a `SQLiteLabelStore`, for example a web server and a script that creates labels. A label from another process reaches the readers within `poll_interval`, a quarter of a second by default.

For several machines, write a store on your database. [LabelStore](#atproto_server.labels.LabelStore) has three methods. When your database notifies you about a new label, call `labeler.wake()` instead of waiting for the next check.

### Without asyncio

`Labeler` with `XrpcServer` has the same methods without `await`. WSGI has no WebSocket, so the stream needs a second process:

```python
from atproto_server import XrpcServer
from atproto_server.labels import Labeler

labeler = Labeler(DID, load_private_jwk(json.loads(os.environ['LABELER_KEY'])), SQLiteLabelStore('labels.db'))

server = XrpcServer()
server.include(labeler)

app = server.wsgi(subscriptions='skip')  # gunicorn module:app

if __name__ == '__main__':
    server.serve_subscriptions(port=8001)
```

Send `/xrpc/com.atproto.label.subscribeLabels` to the second process in the configuration of your proxy.

### Change the key

Start the labeler with the new key, then update the DID document. Stored labels are signed again when they are read.

## Streams of your own

The stream of labels is built on a general part that you can use for any subscription. An [EventLog](#atproto_server.events.EventLog) numbers events, replays them from a cursor and then sends new ones, without a gap or a repetition:

```python
from atproto import models
from atproto_server import AsyncXrpcServer, Context
from atproto_server.events import AsyncEventLog, SQLiteEventStore

THREE_DAYS = 3 * 24 * 60 * 60

log = AsyncEventLog(models.ComAtprotoSyncSubscribeRepos, SQLiteEventStore('events.db', max_age=THREE_DAYS))
server = AsyncXrpcServer()


@server.subscription(models.ComAtprotoSyncSubscribeRepos)
def subscribe_repos(params: models.ComAtprotoSyncSubscribeRepos.ServerParams, ctx: Context):
    return log.subscribe(params.cursor, ctx)


async def announce(did: str) -> int:
    event = models.ComAtprotoSyncSubscribeRepos.Identity(did=did, seq=0, time='2026-01-01T00:00:00Z')
    return await log.append(event)  # returns the assigned number
```

The `seq` that you pass is ignored. Events older than `max_age` are deleted. A reader whose cursor is older gets an `OutdatedCursor` message first, and one with a cursor from the future is refused with `FutureCursor`.

A slow reader costs no memory: events are read from the store when it is ready for them.
