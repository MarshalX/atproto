---
description: "Guides to the AT Protocol SDK for Python: posting to Bluesky, OAuth, Firehose and Jetstream, feed generators, labelers, servers, indexers, errors and testing."
seo_title: "Guides: Bluesky and AT Protocol in Python"
---

# Guides

Task-oriented documentation. If you are looking for the signature of a particular method, you want the [API reference](../atproto_client/index.md) instead.

New here? Start with [Quickstart](../getting-started/quickstart.md), then [Concepts](concepts.md).

## Start here

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`book;1em;sd-mr-1` Concepts
:link: concepts
:link-type: doc

DIDs, handles, records, lexicons and NSIDs: the vocabulary behind every method name.
:::

:::{grid-item-card} {octicon}`key;1em;sd-mr-1` Authentication
:link: authentication
:link-type: doc

App passwords, two-factor login, session reuse, and automatic token refresh.
:::

:::{grid-item-card} {octicon}`shield-lock;1em;sd-mr-1` OAuth
:link: oauth
:link-type: doc

Logging users in without their password: clients, scopes, session storage, and token refresh.
:::

:::{grid-item-card} {octicon}`sync;1em;sd-mr-1` Sync and async
:link: async
:link-type: doc

The two clients, what differs between them, and running calls concurrently.
:::

::::

## Doing things on Bluesky

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`pencil;1em;sd-mr-1` Posting
:link: posting
:link-type: doc

Text, rich text, replies, images, video, embeds, and link cards.
:::

:::{grid-item-card} {octicon}`rss;1em;sd-mr-1` Reading content
:link: reading
:link-type: doc

Timelines, threads, profiles, and paging through a cursor.
:::

:::{grid-item-card} {octicon}`people;1em;sd-mr-1` The social graph
:link: social-graph
:link-type: doc

Likes, reposts, follows, mutes, blocks, lists, and starter packs.
:::

:::{grid-item-card} {octicon}`bell;1em;sd-mr-1` Notifications
:link: notifications
:link-type: doc

Reading notifications, unread counts, and polling for new ones.
:::

:::{grid-item-card} {octicon}`comment-discussion;1em;sd-mr-1` Direct messages
:link: direct-messages
:link-type: doc

Conversations, messages, and reactions, on a separate service the client proxies to.
:::

::::

## Working with the protocol

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`repo;1em;sd-mr-1` Records and repositories
:link: records-and-repos
:link-type: doc

Past the convenience methods: namespaces, record sugar, and raw repository operations.
:::

:::{grid-item-card} {octicon}`package;1em;sd-mr-1` Working with models
:link: models
:link-type: doc

NSID aliases, building models, `DotDict`, unknown types, and the record registry.
:::

:::{grid-item-card} {octicon}`checklist;1em;sd-mr-1` String formats
:link: string-formats
:link-type: doc

Handles, DIDs, NSIDs, AT-URIs, TIDs, and how to turn on strict validation.
:::

:::{grid-item-card} {octicon}`id-badge;1em;sd-mr-1` Identity
:link: identity
:link-type: doc

Resolving handles and DIDs, DID documents, and caching the results.
:::

:::{grid-item-card} {octicon}`lock;1em;sd-mr-1` Spaces
:link: spaces
:link-type: doc

Permissioned data: private records, group spaces, members, and syncing a space. In beta.
:::

::::

## Streaming the network

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`broadcast;1em;sd-mr-1` Firehose
:link: firehose
:link-type: doc

Every event on the network, signed and verifiable, as CAR-encoded commits.
:::

:::{grid-item-card} {octicon}`zap;1em;sd-mr-1` Jetstream
:link: jetstream
:link-type: doc

The same events as plain JSON, filtered server-side, plus archive replay.
:::

::::

## Configuration and operations

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`alert;1em;sd-mr-1` Errors and timeouts
:link: error-handling
:link-type: doc

The exception hierarchy, what maps to which status code, timeouts, and rate limits.
:::

:::{grid-item-card} {octicon}`arrow-switch;1em;sd-mr-1` Proxies and labelers
:link: proxies-and-labelers
:link-type: doc

Routing requests to another service, accepting labelers, and what `clone()` shares.
:::

:::{grid-item-card} {octicon}`gear;1em;sd-mr-1` HTTP and transport
:link: http-and-transport
:link-type: doc

Configuring `httpx`: timeouts, retries, proxies, and the low-level invoke methods.
:::

::::

## Building something bigger

::::{grid} 1 2 2 2
:gutter: 3

:::{grid-item-card} {octicon}`plug;1em;sd-mr-1` Building a server
:link: server
:link-type: doc

Serving lexicon methods: handlers, authentication, errors, limits, middleware, tests, and deployment.
:::

:::{grid-item-card} {octicon}`stack;1em;sd-mr-1` Using a web framework
:link: server-frameworks
:link-type: doc

Mounting a server in Flask, Django, FastAPI and other frameworks, with an example for each.
:::

:::{grid-item-card} {octicon}`server;1em;sd-mr-1` Building a feed generator
:link: feed-generator
:link-type: doc

A complete service, end to end: collecting posts, the skeleton endpoint, service auth, and publishing the feed.
:::

:::{grid-item-card} {octicon}`tag;1em;sd-mr-1` Building a labeler
:link: labelers
:link-type: doc

Signing and serving labels, receiving reports, and streams of your own events.
:::

:::{grid-item-card} {octicon}`database;1em;sd-mr-1` Building an indexer
:link: indexer
:link-type: doc

Keeping a database in step with the network: sources, failures, invalid records, and deployment.
:::

:::{grid-item-card} {octicon}`beaker;1em;sd-mr-1` Testing without a network
:link: testing
:link-type: doc

A PDS in memory for tests of bots, firehose consumers, and servers.
:::

:::{grid-item-card} {octicon}`file-code;1em;sd-mr-1` Custom lexicons
:link: ../cli/custom-lexicons
:link-type: doc

Generate typed models and a working client from lexicons of your own.
:::

::::

```{toctree}
:hidden:
:maxdepth: 1

concepts
authentication
oauth
async
posting
reading
social-graph
notifications
direct-messages
records-and-repos
models
string-formats
identity
spaces
firehose
jetstream
error-handling
proxies-and-labelers
http-and-transport
server
server-frameworks
feed-generator
labelers
indexer
testing
```
