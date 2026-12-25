---
description: "Runnable Python examples for Bluesky and the AT Protocol: bots, posts with images and video, direct messages, Firehose, Jetstream, OAuth, labelers and indexers."
seo_title: "Bluesky API examples in Python"
---

# Examples

Every example on these pages is a real file in the [`examples/`](https://github.com/MarshalX/atproto/tree/main/examples) directory of the repository, included here verbatim. Clone the repo and run any of them directly.

They are licensed under [CC0](https://github.com/MarshalX/atproto/blob/main/examples/LICENSE) and so are fully dedicated to the public domain, so use them as the base for your own bots without worrying about copyright.

:::{tip}
Replace `'my-handle'` and `'my-password'` before running anything. Use an [app password](https://bsky.app/settings/app-passwords), not your account password. See [Authentication](../guides/authentication.md).
:::

::::{grid} 1 2 2 2
:gutter: 3

:::{grid-item-card} {octicon}`rocket;1em;sd-mr-1` Basics
:link: basics
:link-type: doc

Post, reply, embed images and video, read a timeline, like, repost, and follow.
:::

:::{grid-item-card} {octicon}`tools;1em;sd-mr-1` Advanced usage
:link: advanced
:link-type: doc

Sessions, pagination, rich text, link cards, direct messages, proxies, and error handling.
:::

:::{grid-item-card} {octicon}`broadcast;1em;sd-mr-1` Firehose
:link: firehose
:link-type: doc

Subscribe to the whole network's repository and label events, and decode the commits.
:::

:::{grid-item-card} {octicon}`zap;1em;sd-mr-1` Jetstream
:link: jetstream
:link-type: doc

The same stream as plain JSON, filtered server-side, plus archive backfill.
:::

:::{grid-item-card} {octicon}`shield-lock;1em;sd-mr-1` OAuth
:link: oauth
:link-type: doc

Log in from the command line with a loopback client and reuse the session.
:::

:::{grid-item-card} {octicon}`lock;1em;sd-mr-1` Spaces
:link: spaces
:link-type: doc

Keep private bookmarks in a personal space. In beta.
:::

:::{grid-item-card} {octicon}`plug;1em;sd-mr-1` Servers and indexers
:link: services
:link-type: doc

A labeler, and an indexer that keeps posts in SQLite.
:::

::::

More live elsewhere because they need their surrounding prose:

- [Custom lexicons](../cli/custom-lexicons.md): generating and using a package from your own lexicon files.
- [Using a web framework](../guides/server-frameworks.md): a server in each of the supported frameworks.
- [Building a feed generator](../guides/feed-generator.md): a complete service, walked through end to end.

```{toctree}
:hidden:
:maxdepth: 1

basics
advanced
firehose
jetstream
oauth
spaces
services
```
