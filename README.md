<p align="center">
    <a href="https://atproto.blue">
        <img alt="The AT Protocol SDK for Python" src="https://github.com/MarshalX/atproto/raw/main/.github/images/logo.png">
    </a>
</p>

<p align="center">
    <b>Build bots, feeds, labelers, servers and apps for Bluesky and the rest of the Atmosphere.</b>
</p>

<p align="center">
    <a href="https://pypi.org/project/atproto/"><img alt="PyPI version" src="https://img.shields.io/pypi/v/atproto"></a>
    <a href="https://pypi.org/project/atproto/"><img alt="Python versions" src="https://img.shields.io/pypi/pyversions/atproto"></a>
    <a href="https://pepy.tech/project/atproto"><img alt="Downloads per month" src="https://img.shields.io/pypi/dm/atproto"></a>
    <a href="https://github.com/MarshalX/atproto/blob/main/LICENSE"><img alt="MIT license" src="https://img.shields.io/pypi/l/atproto"></a>
</p>

<p align="center">
    <a href="https://atproto.blue">Documentation</a>
    •
    <a href="https://atproto.blue/guides/">Guides</a>
    •
    <a href="https://atproto.blue/examples/">Examples</a>
    •
    <a href="https://lex.atproto.blue">Atmosphere lexicons</a>
    •
    <a href="https://atproto.blue/agents/">For AI agents</a>
</p>

```bash
pip install atproto
```

```python
from atproto import Client, client_utils

client = Client()
profile = client.login('my-handle', 'my-password')
print('Welcome,', profile.display_name)

text = client_utils.TextBuilder().text('Hello World from ').link('Python SDK', 'https://atproto.blue')
post = client.send_post(text)
client.like(post.uri, post.cid)
```

Python 3.9 or newer. Log in with an [app password](https://bsky.app/settings/app-passwords), not with the password of your account.

> ⚠️ Until version 1.0.0, a new release can break compatibility. Pin the version you use.

## Features

- 🦋 **Bluesky in a few lines.** [Posts](https://atproto.blue/guides/posting/) with rich text, images and video, [timelines](https://atproto.blue/guides/reading/), likes, follows, [notifications](https://atproto.blue/guides/notifications/) and [direct messages](https://atproto.blue/guides/direct-messages/).
- ⚡ **Sync and async.** `Client` and `AsyncClient` have the same methods.
- 🧩 **The whole protocol, typed.** Every method and [model](https://atproto.blue/models/lexicons/) is generated from the lexicons, with type hints for your editor and type checker.
- 🔐 **OAuth and app passwords.** [OAuth](https://atproto.blue/guides/oauth/) with PAR, PKCE and DPoP, for command line tools and web services. Tokens refresh on their own.
- 📡 **Real-time streams.** [Firehose](https://atproto.blue/guides/firehose/) and [Jetstream](https://atproto.blue/guides/jetstream/), with replay of the archive. An [indexer](https://atproto.blue/guides/indexer/) keeps your database in step with the network.
- 🔌 **Servers.** [Serve any lexicon](https://atproto.blue/guides/server/), a [custom feed](https://atproto.blue/guides/feed-generator/) or a [labeler](https://atproto.blue/guides/labelers/), alone or inside of [Flask, Django, FastAPI and other frameworks](https://atproto.blue/guides/server-frameworks/).
- 🔒 **Spaces.** [Permissioned data](https://atproto.blue/guides/spaces/): private and group records. In beta.
- 🪐 **Any lexicon.** `pip install atproto-lexicons` adds the [services of the Atmosphere](https://lex.atproto.blue), and `atp gen custom` generates code [from your own lexicons](https://atproto.blue/cli/custom-lexicons/).
- 🧪 **Tests without a network.** A [PDS in memory](https://atproto.blue/guides/testing/) for bots, streams and servers.
- 🤖 **Documentation for AI agents.** [`llms.txt`](https://atproto.blue/agents/) and a Markdown copy of every page.

## Examples

### Async

```python
import asyncio

from atproto import AsyncClient


async def main():
    client = AsyncClient()
    await client.login('my-handle', 'my-password')
    await client.send_post('Hello World from Python!')


asyncio.run(main())
```

### Every new post on the network

```python
from atproto import JetstreamClient, models

client = JetstreamClient(params={'collections': [models.ids.AppBskyFeedPost], 'kinds': ['commit']})


def on_message(event):
    if isinstance(event, models.NetworkBskyJetstreamSubscribeEvents.Commit) and event.operation == 'create':
        print(event.did, event.record.text)


client.start(on_message)
```

### Any method of the protocol

```python
from atproto import Client, models

client = Client()
client.login('my-handle', 'my-password')

params = models.AppBskyGraphGetFollows.Params(actor='marshal.dev', limit=10)
response = client.app.bsky.graph.get_follows(params)
print([follow.handle for follow in response.follows])
```

A dictionary works too: `get_follows({'actor': 'marshal.dev', 'limit': 10})`. Both ways are type checked, see [Working with models](https://atproto.blue/guides/models/#building-an-instance).

### Server

```python
from atproto import models
from atproto_server import Context, XrpcServer

server = XrpcServer()


@server.query(models.ComAtprotoIdentityResolveHandle)
def resolve_handle(
    params: models.ComAtprotoIdentityResolveHandle.ServerParams, ctx: Context
) -> models.ComAtprotoIdentityResolveHandle.Response:
    return models.ComAtprotoIdentityResolveHandle.Response(did='did:plc:abc')


if __name__ == '__main__':
    server.run(port=8000)  # for development, needs waitress or werkzeug
```

More programs, ready to run, are in the [examples](https://github.com/MarshalX/atproto/tree/main/examples) folder.

## Optional extras

| Install          | What it adds                                                       |
|------------------|--------------------------------------------------------------------|
| `atproto[redis]` | OAuth sessions, rate limits and the state of repositories in Redis |
| `atproto[zstd]`  | Faster Jetstream on Python 3.14+. Older versions have it already   |

## Documentation

| Section                                                                                            | What is inside                                     |
|----------------------------------------------------------------------------------------------------|----------------------------------------------------|
| [Quickstart](https://atproto.blue/getting-started/quickstart/)                                     | Install, log in, post, read a timeline             |
| [Guides](https://atproto.blue/guides/)                                                             | Posting, OAuth, streams, servers, indexers, errors |
| [Examples](https://atproto.blue/examples/)                                                         | Every runnable example                             |
| [Client](https://atproto.blue/atproto_client/) and [models](https://atproto.blue/models/lexicons/) | The complete reference                             |
| [The `atp` CLI](https://atproto.blue/cli/)                                                         | Code generation, new services, lexicons, indexers  |
| [For AI agents](https://atproto.blue/agents/)                                                      | `llms.txt` and instructions for your project       |

The protocol itself is described at [atproto.com](https://atproto.com/docs), and the API of Bluesky at [bsky.network/docs](https://bsky.network/docs/bluesky-api).

## Help and contributing

- Questions: [discussions](https://github.com/MarshalX/atproto/discussions).
- Bugs and ideas: [issues](https://github.com/MarshalX/atproto/issues/new).
- Changes in every version: [CHANGES.md](https://github.com/MarshalX/atproto/blob/main/CHANGES.md).

Contributions of all sizes are welcome. Install the project with [Poetry](https://python-poetry.org/) and run the checks:

```bash
poetry install --with frameworks,typing
poetry run pytest
poetry run ruff check .
poetry run ruff format --check .
poetry run pyrefly check
poetry run python tests/typing/check.py
```

The `frameworks` and `typing` groups are optional. Without `frameworks`, pytest skips the tests of the web frameworks, and `pyrefly check` reports missing imports. `tests/typing/check.py` runs mypy, pyright and pyrefly over the files in `tests/typing` and needs Python 3.12 or newer. Pass names to run only some of them, for example `check.py mypy`.

## License

[MIT](https://github.com/MarshalX/atproto/blob/main/LICENSE). The examples are in the public domain under [CC0](https://github.com/MarshalX/atproto/blob/main/examples/LICENSE).

The project is maintained by the community. It is not affiliated with or endorsed by Bluesky or the AT Protocol.
