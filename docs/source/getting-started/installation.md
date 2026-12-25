---
description: "Install the AT Protocol SDK for Python with pip install atproto: supported Python versions, what the package contains, optional extras for Redis and zstd, and pinning."
seo_title: "Install the Python SDK for Bluesky and the AT Protocol"
---

# Installation

```bash
pip install atproto
```

Python 3.9 or newer is required.

That single package pulls in everything: the XRPC clients, the generated models for every lexicon the network publishes, the firehose and Jetstream clients, the identity resolvers, the OAuth client, the crypto and JWT helpers, the [server toolkit](../guides/server.md), and the [`atp` command](../cli/index.md).

## Verify it

```bash
python -c "import atproto; print(atproto.__version__)"
atp --help
```

## What you actually installed

The distribution is one PyPI package built from several importable ones. You rarely need to know this, since `from atproto import ...` re-exports most of what the others provide, but it explains the module paths you will see in tracebacks and in this documentation.

| Package                | What lives there                                                           |
| ---------------------- | -------------------------------------------------------------------------- |
| `atproto`              | Import shortcuts to most of what is below.                                 |
| `atproto_cli`          | The `atp` command.                                                         |
| `atproto_client`       | The XRPC clients, generated models, namespaces, and the rich text builder. |
| `atproto_codegen`      | The code generator.                                                        |
| `atproto_core`         | NSID, AT-URI, CID, CAR files, DAG-CBOR, DID documents.                     |
| `atproto_crypto`       | Multibase, `did:key`, signature verification.                              |
| `atproto_firehose`     | The firehose clients and their deployment defaults.                        |
| `atproto_identity`     | Handle and DID resolvers, with caching.                                    |
| `atproto_indexer`      | Handlers for the records and accounts of the network.                      |
| `atproto_jetstream`    | The Jetstream v2 client and its archive replay.                            |
| `atproto_lexicon`      | The lexicon parser, and validation against lexicons.                       |
| `atproto_oauth`        | The OAuth clients, sessions, scopes, and session storage.                  |
| `atproto_repo`         | Repositories: writes, signed commits, and verification.                    |
| `atproto_server`       | XRPC servers, authentication, feed generators, and labelers.               |
| `atproto_space`        | The Spaces (permissioned data) clients, in beta.                           |
| `atproto_subscription` | The websocket subscription runtime the streaming clients are built on.     |
| `atproto_testing`      | Tests of clients and servers without a network.                            |

:::{tip}
Import from `atproto` rather than from the individual packages. It is the stable surface, and it saves you from tracking which package a name currently lives in.

```python
from atproto import AsyncClient, CAR, Client, IdResolver, client_utils, models
```

The exceptions are servers, indexers, repositories and testing tools, which you import from `atproto_server`, `atproto_indexer`, `atproto_repo` and `atproto_testing`.
:::

## Pinning

The SDK is pre-1.0 and does not guarantee compatibility between versions yet. Pin it:

```
atproto~=0.1
```

This matters more than usual if you generate code from [custom lexicons](../cli/custom-lexicons.md): generated packages are only guaranteed to work with the SDK version that produced them.

## Optional extras

```bash
pip install "atproto[redis]"
pip install "atproto[zstd]"
```

`redis`
: Keeps [OAuth sessions](../guides/oauth.md), [rate limits](../guides/server.md#several-processes) and the state of followed repositories in Redis, so that several processes share them.

`zstd`
: Makes [Jetstream](../guides/jetstream.md) a little faster on Python 3.14 and newer. On older versions it is installed already.

A server that you build with the SDK runs in your own web framework or in a standalone server. Both are optional and yours to install: see [Using a web framework](../guides/server-frameworks.md). `server.run()` needs one of `waitress` and `werkzeug`, and with `AsyncXrpcServer` one of `uvicorn` and `hypercorn`.

Ruff is needed only if you run the code generator. It is deliberately not a dependency:

```bash
pip install ruff
```

## Next

- [Quickstart](quickstart.md): log in and send a post.
- [Guides](../guides/index.md): the task-oriented documentation.
- [Examples](../examples/index.md): every runnable example in the repository.
