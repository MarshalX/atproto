---
description: "Give your AI assistant the current documentation of the AT Protocol (Bluesky) SDK for Python: llms.txt, Markdown copies of pages, and instructions for Claude, ChatGPT, Cursor and other agents."
seo_title: "AT Protocol and Bluesky Python SDK for AI agents: llms.txt, Markdown"
---

# For AI agents

Give your assistant one of these links, and it writes code from the current documentation instead of from memory.

| Address | What is inside | When to use it |
|---|---|---|
| [llms.txt](https://atproto.blue/llms.txt) | A short description of the SDK and a map of the documentation | Start here |
| [llms-full.txt](https://atproto.blue/llms-full.txt) | The guides, the examples and the reference in one file, without the models of every lexicon | Indexing and search. It is too large for the context of a chat |

## A Markdown copy of every page

Replace the slash at the end of an address with `.md`. For example, `https://atproto.blue/guides/firehose/` becomes `https://atproto.blue/guides/firehose.md`.

The reference of every lexicon has a copy too, at the path of its NSID: `app.bsky.feed.post` is at `https://atproto.blue/models/app/bsky/feed/post.md`.

The buttons at the top of a page copy its Markdown, or open ChatGPT and Claude with a question about it.

## Instructions for your project

Add this text to `AGENTS.md`, `CLAUDE.md` or the rules of your editor:

```text
Use the Python package atproto for Bluesky and the AT Protocol.
Before you write code, read https://atproto.blue/llms.txt and open the pages you need from there.

- Sync: from atproto import Client. Async: from atproto import AsyncClient. The methods are the same, async ones are awaited.
- Log in with an app password from environment variables: client.login(handle, app_password). For users of an application, use OAuth.
- Reuse the session: save client.export_session_string() and pass it as client.login(session_string=...). Logins are rate limited.
- Common tasks have short methods: send_post, send_image, like, repost, follow, get_timeline, get_profile.
- Every other method is available by its NSID in snake_case: client.app.bsky.graph.get_follows(models.AppBskyGraphGetFollows.Params(actor=handle)). A dict with the same fields works too.
- Models are named after the NSID: models.AppBskyFeedPost.Record, models.ids.AppBskyFeedPost. Fields are in snake_case.
- Build links, mentions and hashtags with client_utils.TextBuilder. Markdown in the text of a post is not rendered.
- Lists are paginated: pass the cursor of the response to the next call until it is None.
- Direct messages need client.with_bsky_chat_proxy() and an app password with access to them.
- To follow new records, use JetstreamClient or atproto_indexer.Indexer. Do not poll.
- Exceptions inherit from atproto.exceptions.AtProtocolError.
- Test with atproto_testing.MemoryPds, not with a real account.
```
