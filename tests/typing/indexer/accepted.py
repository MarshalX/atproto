import typing as t

import typing_extensions as te
from atproto_client import models
from atproto_indexer import (
    AccountEvent,
    AsyncIndexer,
    DeleteEvent,
    IdentityEvent,
    Indexer,
    InvalidRecord,
    JetstreamSource,
    RecordEvent,
    TapSource,
    VerifiedFirehose,
)
from atproto_lexicon.catalog import AsyncLexiconCatalog, LexiconCatalog
from atproto_repo.sync import AsyncRedisSyncState, SQLiteSyncState

Post = models.AppBskyFeedPost

indexer = Indexer(VerifiedFirehose(SQLiteSyncState('sync.db')), validator=LexiconCatalog(), on_failure='skip')
async_indexer = AsyncIndexer(source=TapSource(), validator=AsyncLexiconCatalog())
AsyncIndexer(JetstreamSource(AsyncRedisSyncState('redis://localhost')))


@indexer.on(models.AppBskyFeedPost, actions=('create',))
def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
    te.assert_type(event.record, models.AppBskyFeedPost.Record)
    te.assert_type(event.record.text, str)
    te.assert_type(event.uri, str)


@indexer.on('com.example.note')
def save_note(event: RecordEvent[t.Dict[str, t.Any]]) -> None: ...


@indexer.on(models.AppBskyFeedPost)
def save_anything(event: RecordEvent[object]) -> None: ...


@indexer.on_delete(models.AppBskyFeedPost)
def drop_post(event: DeleteEvent) -> None: ...


@indexer.on_identity
def update_handle(event: IdentityEvent) -> None: ...


@indexer.on_account
def update_account(event: AccountEvent) -> None: ...


@indexer.on_invalid
def note_invalid(event: InvalidRecord) -> None: ...


@async_indexer.on(models.AppBskyFeedPost, actions=('create', 'update'))
async def save_post_async(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
    te.assert_type(event.record.text, str)


@async_indexer.on('com.example.note')
async def save_note_async(event: RecordEvent[t.Dict[str, t.Any]]) -> None: ...


@async_indexer.on_delete('com.example.note')
async def drop_note(event: DeleteEvent) -> None: ...


@async_indexer.on_identity
async def update_handle_async(event: IdentityEvent) -> None: ...


@async_indexer.on_account
async def update_account_async(event: AccountEvent) -> None: ...


@async_indexer.on_invalid
async def note_invalid_async(event: InvalidRecord) -> None: ...
