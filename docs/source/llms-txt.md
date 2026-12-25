---
orphan: true
nosearch: true
---

# The AT Protocol SDK for Python

> Python SDK for the AT Protocol and Bluesky: clients with typed models of every lexicon, OAuth, Firehose and Jetstream streams, XRPC servers, feed generators, labelers, indexers, and tools for repositories, identities and custom lexicons. Sync and async.

- Install: `pip install atproto`, import `atproto`. Python 3.9 and newer. Extras: `redis`, `zstd`.
- Sync: `from atproto import Client`. Async: `from atproto import AsyncClient`, with the same methods and `await`.
- Log in: `client.login(handle, app_password)`. Use an app password, not the password of the account. For users of an application, use OAuth.
- Logins are rate limited. Save `client.export_session_string()` and pass it as `client.login(session_string=...)`.
- Common tasks have short methods: `send_post`, `send_image`, `like`, `repost`, `follow`, `get_timeline`, `get_profile`.
- Every method of the protocol is available by its NSID in snake_case: `client.app.bsky.graph.get_follows(models.AppBskyGraphGetFollows.Params(actor=handle))`. A dict with the same fields works too.
- Models are named after the NSID: `models.AppBskyFeedPost.Record` is the record of `app.bsky.feed.post`. Fields are in snake_case.
- Links, mentions and hashtags are built with `client_utils.TextBuilder`. Markdown in the text of a post is not rendered.
- Direct messages need `client.with_bsky_chat_proxy()` and an app password with access to them.
- Servers, indexers, repositories and testing tools are imported from `atproto_server`, `atproto_indexer`, `atproto_repo` and `atproto_testing`. They come with the same package.
- Exceptions inherit from `atproto.exceptions.AtProtocolError`.
- Before version 1.0.0 releases can break compatibility. Pin the version.

## Getting started

- {doc}`Installation <getting-started/installation>`: requirements, packages, extras.
- {doc}`Quickstart <getting-started/quickstart>`: log in, post, like, read a timeline.
- {doc}`Concepts <guides/concepts>`: handles, DIDs, records, lexicons and NSIDs in terms of the SDK.

## Bluesky

- {doc}`Authentication <guides/authentication>`: app passwords, 2FA, reuse of sessions.
- {doc}`OAuth <guides/oauth>`: command line tools, web services, scopes, storage of sessions.
- {doc}`Posting <guides/posting>`: rich text, replies, images, video, link cards.
- {doc}`Reading <guides/reading>`: timelines, threads, profiles, pagination.
- {doc}`Social graph <guides/social-graph>`: likes, follows, mutes, blocks, lists, starter packs.
- {doc}`Notifications <guides/notifications>`: reading, counting, marking as seen.
- {doc}`Direct messages <guides/direct-messages>`: conversations, messages, reactions.

## Protocol

- {doc}`Records and repositories <guides/records-and-repos>`: namespaces, records of any type, batch writes.
- {doc}`Working with models <guides/models>`: building, converting and checking models.
- {doc}`String formats <guides/string-formats>`: validation of handles, DIDs, AT-URIs and others.
- {doc}`Identity <guides/identity>`: resolving handles and DIDs, caching.
- {doc}`Spaces <guides/spaces>`: permissioned data, in beta.
- {doc}`Custom lexicons <cli/custom-lexicons>`: typed models and clients from your own lexicons.
- [Atmosphere lexicons](https://lex.atproto.blue): the `atproto-lexicons` package with third-party lexicons.

## Streams

- {doc}`Jetstream <guides/jetstream>`: events as JSON, filters, cursors, replay of the archive.
- {doc}`Firehose <guides/firehose>`: signed commits, decoding of CAR blocks, labels.
- {doc}`Building an indexer <guides/indexer>`: a database in step with the network, with retries and recovery.

## Servers

- {doc}`Building a server <guides/server>`: handlers, authentication, errors, limits, deployment.
- {doc}`Using a web framework <guides/server-frameworks>`: Flask, Django, FastAPI and others.
- {doc}`Building a feed generator <guides/feed-generator>`: a custom feed from start to end.
- {doc}`Building a labeler <guides/labelers>`: signing and serving labels, reports.

## Operations

- {doc}`Error handling <guides/error-handling>`: exceptions, timeouts, rate limits.
- {doc}`HTTP and transport <guides/http-and-transport>`: configuration of httpx, proxies, own requests.
- {doc}`Proxies and labelers <guides/proxies-and-labelers>`: requests to other services through the PDS.
- {doc}`Async <guides/async>`: concurrent calls and what differs from sync.
- {doc}`Testing <guides/testing>`: a PDS in memory for tests.

## Reference

- {doc}`Client <atproto_client/client>`: methods of `Client` and `AsyncClient`.
- {doc}`Namespaces <atproto_client/namespace>`: every method of the protocol. The page is very large.
- {doc}`Lexicons <models/lexicons>`: models of every lexicon. The page of a lexicon is at the path of its NSID, such as {doc}`app.bsky.feed.post <models/app/bsky/feed/post>`.
- {doc}`Server <atproto_server/index>`, {doc}`Indexer <atproto_indexer/index>`, {doc}`OAuth <atproto_oauth/index>`, {doc}`Jetstream <atproto_jetstream/index>`, {doc}`Firehose <atproto_firehose/index>`, {doc}`Identity <atproto_identity/index>`, {doc}`Repository <atproto_repo/index>`, {doc}`Testing <atproto_testing/index>`.
- {doc}`Core <atproto_core/index>`: `AtUri`, `CAR`, `CID`, `NSID`, DAG-CBOR and DID documents.
- {doc}`Exceptions <exceptions>`.
- {doc}`The atp CLI <cli/index>`: code generation, new services, lexicons.

## Examples

- {doc}`Basics <examples/basics>`: posts, replies, images, video, likes.
- {doc}`Advanced usage <examples/advanced>`: sessions, pagination, link cards, direct messages.
- {doc}`Jetstream <examples/jetstream>` and {doc}`Firehose <examples/firehose>`.
- {doc}`OAuth <examples/oauth>`, {doc}`Spaces <examples/spaces>`, {doc}`Servers and indexers <examples/services>`.

## Optional

- [llms-full.txt](https://atproto.blue/llms-full.txt): the documentation in one file without the models of every lexicon, very large.
- {doc}`Changelog <change_log>`: what every version changed.
