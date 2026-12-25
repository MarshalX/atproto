import typing as t

import typing_extensions as te
from atproto import models
from atproto_server import AsyncXrpcServer, Context, XrpcServer
from atproto_server.auth import ServiceCredentials
from atproto_server.feeds import AsyncFeedAuth, AsyncFeedGenerator, FeedAuth, FeedGenerator
from atproto_server.well_known import DidService, DidWebDocument, HandleWellKnown

Skeleton = models.AppBskyFeedGetFeedSkeleton

public = FeedGenerator(service_did='did:web:example.com')
personal = AsyncFeedGenerator(service_did='did:web:example.com', auth=AsyncFeedAuth('did:web:example.com').optional())
required = FeedGenerator(service_did='did:web:example.com', auth=FeedAuth('did:web:example.com'))

te.assert_type(public, FeedGenerator[None])
te.assert_type(personal, AsyncFeedGenerator[t.Optional[ServiceCredentials]])


@public.feed('at://did:plc:abc/app.bsky.feed.generator/a')
def feed_1(params: Skeleton.ServerParams, ctx: Context[None]) -> Skeleton.Response:
    te.assert_type(params.limit, int)
    return Skeleton.Response(feed=[])


@personal.feed('at://did:plc:abc/app.bsky.feed.generator/a')
async def feed_2(params: Skeleton.ServerParams, ctx: Context[t.Optional[ServiceCredentials]]) -> Skeleton.Response:
    return Skeleton.Response(feed=[], cursor=ctx.auth.did if ctx.auth else None)


@personal.feed('at://did:plc:abc/app.bsky.feed.generator/b')
def feed_3(params: Skeleton.ServerParams, ctx: Context[t.Optional[ServiceCredentials]]) -> Skeleton.Response:
    return Skeleton.Response(feed=[])


@required.feed('at://did:plc:abc/app.bsky.feed.generator/a')
def feed_4(params: Skeleton.ServerParams, ctx: Context[ServiceCredentials]) -> Skeleton.Response:
    return Skeleton.Response(feed=[], cursor=ctx.auth.did)


server = XrpcServer()
server.include(public)
server.http_routes.update(HandleWellKnown({'example.com': 'did:plc:abc'}).http_routes)

async_server = AsyncXrpcServer()
async_server.include(personal)
async_server.http_routes.update(
    DidWebDocument('did:web:example.com', services=[DidService('#a', 'A')], keys={}).http_routes
)
