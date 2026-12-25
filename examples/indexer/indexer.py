import sqlite3
from contextlib import closing

from atproto import models
from atproto_indexer import AccountEvent, DeleteEvent, Indexer, RecordEvent, VerifiedFirehose
from atproto_repo.sync import SQLiteSyncState

ACCOUNTS = {'did:plc:kvwvcn5iqfooopmyzvb4qzba'}

indexer = Indexer(VerifiedFirehose(SQLiteSyncState('sync.db'), dids=ACCOUNTS))


def connect() -> sqlite3.Connection:
    # handlers run in several threads, and SQLite lets one of them write at a time
    return sqlite3.connect('posts.db', timeout=30)


with closing(connect()) as db, db:
    db.execute('CREATE TABLE IF NOT EXISTS posts (uri TEXT PRIMARY KEY, did TEXT, text TEXT)')


@indexer.on(models.AppBskyFeedPost)
def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
    # an event may come twice, so saving the same post again must not fail
    with closing(connect()) as db, db:
        db.execute('INSERT OR REPLACE INTO posts VALUES (?, ?, ?)', (event.uri, event.did, event.record.text))


@indexer.on_delete(models.AppBskyFeedPost)
def delete_post(event: DeleteEvent) -> None:
    with closing(connect()) as db, db:
        db.execute('DELETE FROM posts WHERE uri = ?', (event.uri,))


@indexer.on_account
def delete_account(event: AccountEvent) -> None:
    # the network sends no events for the records of a deleted account
    if event.status == 'deleted':
        with closing(connect()) as db, db:
            db.execute('DELETE FROM posts WHERE did = ?', (event.did,))


if __name__ == '__main__':
    indexer.run()
