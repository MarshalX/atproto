import typing as t

from atproto_client import models
from atproto_indexer import AsyncIndexer, DeleteEvent, IdentityEvent, Indexer, RecordEvent, TapSource
from atproto_lexicon.catalog import AsyncLexiconCatalog, LexiconCatalog

indexer = Indexer(TapSource())
async_indexer = AsyncIndexer(TapSource())

Indexer(TapSource(), validator=AsyncLexiconCatalog())  # pyrefly: ignore[bad-argument-type]
AsyncIndexer(TapSource(), validator=LexiconCatalog())  # pyrefly: ignore[bad-argument-type]
Indexer(TapSource(), on_failure='ignore')  # pyrefly: ignore[bad-argument-type]


def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
    event.rkey = ''  # pyrefly: ignore[read-only]


def save_like(event: RecordEvent[models.AppBskyFeedLike.Record]) -> None: ...


def save_note(event: RecordEvent[t.Dict[str, t.Any]]) -> None: ...


async def save_post_async(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None: ...


def drop_post(event: DeleteEvent) -> None: ...


def update_handle(event: IdentityEvent) -> None: ...


indexer.on(models.AppBskyFeedPost)(save_like)  # pyrefly: ignore[bad-argument-type]
indexer.on(models.AppBskyFeedPost)(save_note)  # pyrefly: ignore[bad-argument-type]
indexer.on(models.AppBskyFeedPost)(drop_post)  # pyrefly: ignore[bad-argument-type]
indexer.on('app.bsky.feed.post')(save_post)  # pyrefly: ignore[bad-argument-type]
indexer.on(models.AppBskyFeedPost, actions=('delete',))  # pyrefly: ignore[no-matching-overload]
indexer.on(models.AppBskyFeedGetTimeline)  # pyrefly: ignore[no-matching-overload]
indexer.on_delete(models.AppBskyFeedPost)(update_handle)  # pyrefly: ignore[bad-argument-type]
indexer.on_account(update_handle)  # pyrefly: ignore[bad-argument-type]

indexer.on(models.AppBskyFeedPost)(save_post_async)  # pyrefly: ignore[bad-argument-type]
async_indexer.on(models.AppBskyFeedPost)(save_post)  # pyrefly: ignore[bad-argument-type]
