import typing as t

from atproto_core._sqlite import Database

from atproto_repo.sync.state import RepoState

if t.TYPE_CHECKING:
    import os

    from atproto_repo.sync.state import Reason, Records

_SCHEMA_VERSION: t.Final = 1
_SCHEMA: t.Final = (
    (
        'CREATE TABLE repo (did TEXT PRIMARY KEY, rev TEXT, data TEXT, synchronized INTEGER NOT NULL, inactive TEXT, '
        'attempts INTEGER NOT NULL, retry_at REAL NOT NULL, error TEXT, reason TEXT)'
    ),
    'CREATE INDEX repo_due ON repo (retry_at) WHERE synchronized = 0 AND inactive IS NULL',
    (
        'CREATE TABLE record (did TEXT NOT NULL, path TEXT NOT NULL, cid TEXT NOT NULL, PRIMARY KEY (did, path)) '
        'WITHOUT ROWID'
    ),
    'CREATE TABLE cursor (source TEXT PRIMARY KEY, value INTEGER NOT NULL)',
)


class SQLiteSyncState:
    """State in one SQLite file, for both trackers. Threads and processes of one machine can share it.

    Warning:
        The file must be on a local disk and used for nothing else.

    Args:
        path: Path of the file. Created on first use.
    """

    def __init__(self, path: t.Union[str, 'os.PathLike[str]']) -> None:
        # what a power failure takes back, the cursor included, is received again
        self._database = Database(path, _SCHEMA, _SCHEMA_VERSION, synchronous='NORMAL')

    def get(self, did: str) -> t.Optional[RepoState]:
        """Get the state of a repository, or None if it is unknown."""
        with self._database.connect() as connection:
            row = connection.execute(
                'SELECT did, rev, data, synchronized, inactive, attempts, retry_at, error, reason '
                'FROM repo WHERE did = ?',
                (did,),
            ).fetchone()

        if row is None:
            return None

        did, rev, data, synchronized, inactive, attempts, retry_at, error, reason = row
        return RepoState(did, rev, data, bool(synchronized), inactive, attempts, retry_at, error, reason)

    def save(self, state: RepoState, records: 'Records') -> None:
        """Save the state and changed records together, or nothing at all. A record without a CID is removed."""
        removed = [(state.did, path) for path, cid in records.items() if cid is None]
        written = [(state.did, path, cid) for path, cid in records.items() if cid is not None]
        row = (
            state.did,
            state.rev,
            state.data,
            state.synchronized,
            state.inactive,
            state.attempts,
            state.retry_at,
            state.error,
            state.reason,
        )

        with self._database.write() as connection:
            connection.execute('INSERT OR REPLACE INTO repo VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', row)
            connection.executemany('DELETE FROM record WHERE did = ? AND path = ?', removed)
            connection.executemany('INSERT OR REPLACE INTO record VALUES (?, ?, ?)', written)

    def get_records(self, did: str) -> t.Dict[str, str]:
        """Get the CIDs of the records of a repository by path."""
        with self._database.connect() as connection:
            return dict(connection.execute('SELECT path, cid FROM record WHERE did = ?', (did,)).fetchall())

    def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get DIDs of active accounts to synchronize whose `retry_at` has come, the earliest first."""
        with self._database.connect() as connection:
            rows = connection.execute(
                'SELECT did FROM repo WHERE synchronized = 0 AND inactive IS NULL AND retry_at <= ? '
                'ORDER BY retry_at LIMIT ?',
                (now, limit),
            ).fetchall()

        return [did for (did,) in rows]

    def count_waiting(self) -> t.Dict['Reason', int]:
        """Count active accounts to synchronize by reason, those whose `retry_at` has not come included."""
        with self._database.connect() as connection:
            return dict(
                connection.execute(
                    'SELECT reason, COUNT(*) FROM repo WHERE synchronized = 0 AND inactive IS NULL GROUP BY reason'
                ).fetchall()
            )

    def get_cursor(self, source: str) -> t.Optional[int]:
        """Get the position in a stream, or None if none is stored."""
        with self._database.connect() as connection:
            row = connection.execute('SELECT value FROM cursor WHERE source = ?', (source,)).fetchone()

        return None if row is None else row[0]

    def set_cursor(self, source: str, cursor: int) -> None:
        """Store the position in a stream."""
        with self._database.write() as connection:
            connection.execute('INSERT OR REPLACE INTO cursor VALUES (?, ?)', (source, cursor))

    def close(self) -> None:
        """Close the file. It is opened again when it is used."""
        self._database.close()
