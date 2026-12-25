"""Feeds that every type checker must refuse."""

import typing as t

from atproto import models
from atproto_server import Context, XrpcServer
from atproto_server.auth import ServiceCredentials
from atproto_server.feeds import AsyncFeedAuth, AsyncFeedGenerator, FeedAuth, FeedGenerator

Skeleton = models.AppBskyFeedGetFeedSkeleton

public = FeedGenerator(service_did='did:web:example.com')
personal = FeedGenerator(service_did='did:web:example.com', auth=FeedAuth('did:web:example.com').optional())


@public.feed('at://did:plc:abc/app.bsky.feed.generator/a')  # pyrefly: ignore[bad-argument-type]
def feed_1(params: Skeleton.ServerParams, ctx: Context[ServiceCredentials]) -> Skeleton.Response:
    return Skeleton.Response(feed=[])


@personal.feed('at://did:plc:abc/app.bsky.feed.generator/a')  # pyrefly: ignore[bad-argument-type]
def feed_2(params: Skeleton.ServerParams, ctx: Context[ServiceCredentials]) -> Skeleton.Response:
    return Skeleton.Response(feed=[])


@public.feed('at://did:plc:abc/app.bsky.feed.generator/b')  # pyrefly: ignore[bad-argument-type]
def feed_3(params: Skeleton.ServerParams, ctx: Context[None]) -> t.List[str]:
    return []


@public.feed('at://did:plc:abc/app.bsky.feed.generator/c')  # pyrefly: ignore[bad-argument-type]
async def feed_4(params: Skeleton.ServerParams, ctx: Context[None]) -> Skeleton.Response:
    return Skeleton.Response(feed=[])


FeedGenerator(service_did='did:web:a.com', auth=AsyncFeedAuth('did:web:a.com'))  # pyrefly: ignore[bad-argument-type]
XrpcServer().include(AsyncFeedGenerator(service_did='did:web:a.com'))  # pyrefly: ignore[bad-argument-type]
