---
description: "Python SDK for Bluesky and the AT Protocol: bots, custom feeds, labelers, OAuth, Firehose and Jetstream, XRPC servers. Typed models of every lexicon, sync and async."
seo_title: "AT Protocol SDK for Python: Bluesky API client, feeds, bots, servers"
---

# The AT Protocol SDK for Python

**Build bots, feeds, labelers, servers and apps for Bluesky and the rest of the Atmosphere.**

Clients for every method of the protocol, OAuth, real-time streams, and servers for your own lexicons. Typed, documented, sync and async.

```bash
pip install atproto
```

::::{tab-set}

:::{tab-item} Sync
:sync: sync

```python
from atproto import Client, client_utils

client = Client()
profile = client.login('my-handle', 'my-password')
print('Welcome,', profile.display_name)

text = client_utils.TextBuilder().text('Hello World from ').link('Python SDK', 'https://atproto.blue')
post = client.send_post(text)
client.like(post.uri, post.cid)
```
:::

:::{tab-item} Async
:sync: async

```python
import asyncio

from atproto import AsyncClient, client_utils


async def main():
    client = AsyncClient()
    profile = await client.login('my-handle', 'my-password')
    print('Welcome,', profile.display_name)

    text = client_utils.TextBuilder().text('Hello World from ').link('Python SDK', 'https://atproto.blue')
    post = await client.send_post(text)
    await client.like(post.uri, post.cid)


asyncio.run(main())
```
:::

:::{tab-item} Stream
:sync: stream

```python
from atproto import JetstreamClient, models

client = JetstreamClient(params={'collections': [models.ids.AppBskyFeedPost], 'kinds': ['commit']})


def on_message(event):
    if isinstance(event, models.NetworkBskyJetstreamSubscribeEvents.Commit) and event.operation == 'create':
        print(event.did, event.record.text)


client.start(on_message)
```
:::

:::{tab-item} Server
:sync: server

```python
from atproto import models
from atproto_server import Context, XrpcServer

server = XrpcServer()


@server.query(models.ComAtprotoIdentityResolveHandle)
def resolve_handle(
    params: models.ComAtprotoIdentityResolveHandle.ServerParams, ctx: Context
) -> models.ComAtprotoIdentityResolveHandle.Response:
    return models.ComAtprotoIdentityResolveHandle.Response(did='did:plc:abc')
```
:::

::::

Log in with an [app password](https://bsky.app/settings/app-passwords), not with the password of your account. See [Authentication](guides/authentication.md).

:::{warning}
Until version 1.0.0, a new release can break compatibility. Pin the version you use.
:::

## What you can build

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`dependabot;1em;sd-mr-1` Bots
:link: guides/posting
:link-type: doc

Posts with rich text, images and video, replies, likes, notifications and direct messages.
:::

:::{grid-item-card} {octicon}`rss;1em;sd-mr-1` Custom feeds
:link: guides/feed-generator
:link-type: doc

A feed generator from start to end: collect posts, serve the feed, and publish it.
:::

:::{grid-item-card} {octicon}`shield-lock;1em;sd-mr-1` Apps with OAuth
:link: guides/oauth
:link-type: doc

Log users in without their password, from a command line tool or a website.
:::

:::{grid-item-card} {octicon}`database;1em;sd-mr-1` Indexers
:link: guides/indexer
:link-type: doc

Your own database in step with the network, from the Firehose, Jetstream or Tap.
:::

:::{grid-item-card} {octicon}`tag;1em;sd-mr-1` Labelers
:link: guides/labelers
:link-type: doc

Sign and serve labels, stream them, and receive reports.
:::

:::{grid-item-card} {octicon}`plug;1em;sd-mr-1` Servers
:link: guides/server
:link-type: doc

Any lexicon, on its own or inside of Flask, Django, FastAPI and other frameworks.
:::

::::

## Where to start

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} {octicon}`rocket;1em;sd-mr-1` Quickstart
:link: getting-started/quickstart
:link-type: doc

Install it, log in, send a post, read a timeline. Five minutes.
:::

:::{grid-item-card} {octicon}`book;1em;sd-mr-1` Guides
:link: guides/index
:link-type: doc

Posting, reading, streaming, identity and errors, organised by what you are trying to do.
:::

:::{grid-item-card} {octicon}`code-square;1em;sd-mr-1` Examples
:link: examples/index
:link-type: doc

Every runnable example in the repository, ready to copy.
:::

:::{grid-item-card} {octicon}`package;1em;sd-mr-1` Model reference
:link: models/lexicons
:link-type: doc

Every lexicon as a Pydantic model, browsable by NSID.
:::

:::{grid-item-card} {octicon}`file-code;1em;sd-mr-1` Custom lexicons
:link: cli/custom-lexicons
:link-type: doc

Typed models and a client from lexicons of your own. No fork required.
:::

:::{grid-item-card} {octicon}`sparkle-fill;1em;sd-mr-1` For AI agents
:link: agents
:link-type: doc

`llms.txt`, a Markdown copy of every page, and instructions for your project.
:::

::::

:::{card} {octicon}`telescope;1em;sd-mr-1` Atmosphere lexicons
:link: https://lex.atproto.blue

Building on Teal.fm, Tangled, Leaflet or another service? `pip install atproto-lexicons` adds typed models and client methods for third-party lexicons, rebuilt daily from what each service publishes. Search the catalog at **lex.atproto.blue**.
:::

## Documentation of the protocol

This site documents the *Python SDK*. For the protocol itself, go to the source:

- [atproto.com](https://atproto.com/docs): the guides and specifications of the protocol
- [bsky.network/docs](https://bsky.network/docs/bluesky-api): the Bluesky API, rate limits, and the network services
- [Glossary](https://atproto.com/guides/glossary): the canonical definitions

[Concepts](guides/concepts.md) is a short bridge between that vocabulary and the names in this SDK.

## Getting help

- [Start a discussion](https://github.com/MarshalX/atproto/discussions/new) to ask a question
- [Open an issue](https://github.com/MarshalX/atproto/issues/new) to report a bug or request a feature

```{toctree}
:caption: 🚀 Getting started
:maxdepth: 2

getting-started/installation
getting-started/quickstart
```

```{toctree}
:caption: 📚 Guides
:maxdepth: 2

guides/index
agents
```

```{toctree}
:caption: 💡 Examples
:maxdepth: 2

examples/index
```

```{toctree}
:caption: 🛠 CLI & code generation
:maxdepth: 2

cli/index
```

```{toctree}
:caption: 🎛 Clients
:maxdepth: 3

atproto_client/index
```

```{toctree}
:caption: 📖 Models
:maxdepth: 4

Lexicons <models/lexicons>
Core <models/core>
```

```{toctree}
:caption: 📡 Firehose & Jetstream
:maxdepth: 2

atproto_firehose/index
atproto_jetstream/index
atproto_subscription/index
```

```{toctree}
:caption: 🧩 Servers & indexers
:maxdepth: 2

atproto_server/index
atproto_indexer/index
atproto_testing/index
```

```{toctree}
:caption: 🧱 Advanced
:maxdepth: 2

atproto_core/index
atproto_identity/index
atproto_oauth/index
atproto_space/index
atproto_crypto/index
atproto_repo/index
atproto_lexicon/index
exceptions
```

```{toctree}
:caption: 🛠 Development
:hidden:

change_log
security
licence
```

```{toctree}
:caption: 🔗 Project Links
:hidden:

GitHub <https://github.com/MarshalX/atproto>
PyPI <https://pypi.org/project/atproto/>
Atmosphere lexicons <https://lex.atproto.blue>
Author <https://github.com/MarshalX>
AT Protocol Docs <https://atproto.com/>
Bluesky Docs <https://bsky.network/docs/bluesky-api>
```
