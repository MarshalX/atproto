---
description: "Build a custom Bluesky feed in Python from start to end: the skeleton endpoint, cursors, service authentication, interactions, collecting posts and publishing."
seo_title: "Build a custom Bluesky feed generator in Python"
---

# Building a feed generator

A feed generator is a service you run that answers one question: *given a cursor and a limit, which posts belong in this feed?* Bluesky calls your endpoint, you return a list of post URIs, and the app hydrates and renders them. You never serve post content, only an ordering.

:::{tip}
There is a complete, working implementation to clone and modify: [MarshalX/bluesky-feed-generator](https://github.com/MarshalX/bluesky-feed-generator). Read [the protocol-level overview](https://github.com/bluesky-social/feed-generator#overview) for the parts that are not Python.
:::

## Serve a feed

```python
from atproto import models
from atproto_server import Context, XrpcServer
from atproto_server.feeds import FeedGenerator

feeds = FeedGenerator(service_did='did:web:feed.example.com')


@feeds.feed('at://did:plc:abc/app.bsky.feed.generator/cats')
def cats(
    params: models.AppBskyFeedGetFeedSkeleton.ServerParams, ctx: Context
) -> models.AppBskyFeedGetFeedSkeleton.Response:
    posts, cursor = find_cat_posts(params.cursor, params.limit)
    return models.AppBskyFeedGetFeedSkeleton.Response(
        feed=[models.AppBskyFeedDefs.SkeletonFeedPost(post=uri) for uri in posts],
        cursor=cursor,
    )


server = XrpcServer()
server.include(feeds)

if __name__ == '__main__':
    server.run(port=8000)  # for development
```

`find_cat_posts` is your algorithm. The rest of the service is done:

`/xrpc/app.bsky.feed.getFeedSkeleton`
: Calls the function of the requested feed. Any other feed is answered with the `UnknownFeed` error.

`/xrpc/app.bsky.feed.describeFeedGenerator`
: Lists the feeds. Pass `privacy_policy=` and `terms_of_service=` to `FeedGenerator` to add the links.

`/.well-known/did.json`
: The DID document that tells the network where a `did:web` service is. With a `did:plc` it is not served, because the PLC directory has it.

Register as many feeds as you like, each with its own function. The URI is the one you get when you [publish the feed](#publish-the-feed). It must contain your DID, not your handle.

### Run it

In production, use a server for the kind of application you have:

- `app = server.wsgi()` is a WSGI application, for example for waitress or gunicorn.
- To add the feeds to an existing Flask application, call `mount_xrpc(app, server)` from `atproto_server.ext.flask`. Other frameworks have the same function in their own module.
- For asynchronous code, use `AsyncFeedGenerator` with `AsyncXrpcServer`, and `app = server.asgi()` with uvicorn. The functions of feeds can then be `async def`.

Bluesky has to reach the service over HTTPS at the host of its DID.

### Page through posts

`params.limit` is always a number from 1 to 100. `params.cursor` is `None` for the first page, and then whatever you returned with the previous one.

The cursor is yours to define. An offset repeats posts when new ones arrive, so encode the position of the last post instead, such as its time and CID. Anyone can send any cursor, so refuse one that you cannot read:

```python
from datetime import datetime, timezone

from atproto_server.exceptions import InvalidRequestError


def parse_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        timestamp, cid = cursor.split('::')
        return datetime.fromtimestamp(int(timestamp) / 1000, timezone.utc), cid
    except (ValueError, OverflowError, OSError):
        raise InvalidRequestError('Malformed cursor')
```

Bluesky stops at an empty page, even if it has a cursor.

## Know who is asking

Bluesky sends a token that is signed with the key of the viewer. By default it is ignored, which is right for a feed that is the same for everyone. For a personalized feed, check it with `FeedAuth`:

```python
from atproto_server.auth import ServiceCredentials
from atproto_server.feeds import FeedAuth, FeedGenerator

DID = 'did:web:feed.example.com'
feeds = FeedGenerator(service_did=DID, auth=FeedAuth(DID).optional())


@feeds.feed('at://did:plc:abc/app.bsky.feed.generator/following-cats')
def following_cats(
    params: models.AppBskyFeedGetFeedSkeleton.ServerParams, ctx: Context['ServiceCredentials | None']
) -> models.AppBskyFeedGetFeedSkeleton.Response:
    viewer = ctx.auth.did if ctx.auth else None
    ...
```

With `optional()`, a request without a token gets through and `ctx.auth` is `None`. Without `optional()` it is refused. A token that is expired, forged, or meant for another service or method is always refused.

The first request of every viewer looks up their DID document over the network. After that it is cached in memory. In asynchronous code, use `AsyncFeedAuth`.

## Receive interactions

If the record of the feed has `accepts_interactions=True`, the app offers "show more" and "show less" buttons and reports what viewers do. Handle the reports like any other method, and register it before `server.include(feeds)`:

```python
@feeds.procedure(models.AppBskyFeedSendInteractions)
def save_interactions(
    data: models.AppBskyFeedSendInteractions.ServerData, ctx: Context['ServiceCredentials | None']
) -> models.AppBskyFeedSendInteractions.Response:
    for interaction in data.interactions:
        print(interaction.event, interaction.item)

    return models.AppBskyFeedSendInteractions.Response()
```

To tell which request an interaction belongs to, return a `req_id` with the feed. It comes back as `interaction.req_id`.

## Collect posts

A feed needs posts to choose from. The usual way is to read the stream of all new posts and store those that match:

- [Jetstream](jetstream.md) sends plain JSON and filters on the server. Start with it, as the template linked above does.
- [Firehose](firehose.md) sends signed commits. Use it when you need to verify what you receive.

Whichever you use:

- **Store the cursor** of the stream from time to time, and continue from it after a restart.
- **Process deletions.** Otherwise the feed keeps URIs of posts that no longer exist.
- **Consider backdated posts.** People who import their history from elsewhere can flood a feed with old posts. Compare `record.created_at` with the current time.

:::{warning}
If you run several workers, run the stream as its **own process**. Otherwise every worker opens its own connection and stores the same posts.
:::

## Publish the feed

The feed appears in the app once there is an `app.bsky.feed.generator` record in *your* repository that points at your service.

```python
from atproto import Client, models

client = Client()
client.login('my-handle.bsky.social', 'my-app-password')

response = client.com.atproto.repo.put_record(
    models.ComAtprotoRepoPutRecord.Data(
        repo=client.me.did,
        collection=models.ids.AppBskyFeedGenerator,
        rkey='cats',
        record=models.AppBskyFeedGenerator.Record(
            did='did:web:feed.example.com',
            display_name='Cats',
            description='Only cats',
            accepts_interactions=False,
            created_at=client.get_current_time_iso(),
        ),
    )
)

print('Feed URI:', response.uri)
```

The `did` must be the `service_did` of your service. For a video feed, also set `content_mode='app.bsky.feed.defs#contentModeVideo'`.

`rkey` is a stable name you choose, so running this again updates the feed instead of creating a second one. Deleting the record removes the feed from the network, along with all of its likes.

:::{note}
`did:web:<hostname>` is the easy identity: it needs no registration. It binds your feed to that domain forever, though. If you expect to change domains, use a `did:plc` instead.
:::

## Host more under the same DID

A DID has only one document. If the same `did:web` also offers another service, or needs a key or a handle, turn off the built-in document and describe everything yourself:

```python
from atproto_server.well_known import DidService, DidWebDocument, HandleWellKnown

DID = 'did:web:feed.example.com'
feeds = FeedGenerator(service_did=DID, did_document=False)

document = DidWebDocument(
    DID,
    services=[
        DidService('#bsky_fg', 'BskyFeedGenerator'),
        DidService('#my_app', 'MyAppService', 'https://api.example.com'),
    ],
)
server.http_routes.update(document.http_routes)
```

`HandleWellKnown({'feed.example.com': DID})` is added the same way. It serves `/.well-known/atproto-did`, which proves that a handle belongs to a DID.

## Where to go from here

- [Jetstream](jetstream.md) and [Firehose](firehose.md): the two ways to collect posts.
- [Working with models](models.md): how to read the records you receive.
- [Identity](identity.md): resolvers and caching.
- [Authentication](../atproto_server/auth.md): how tokens are verified, if you build a service without `FeedGenerator`.
