import time
import typing as t

from atproto_core._sqlite import Database, run_in_thread

from atproto_oauth._lease import DEFAULT_LEASE, DEFAULT_LOCK_TIMEOUT, hold_lease, hold_lease_async
from atproto_oauth.models import OAuthSessionData, OAuthStateData
from atproto_oauth.stores._codec import Cipher, Codec
from atproto_oauth.stores._protocols import DEFAULT_STATE_TTL

if t.TYPE_CHECKING:
    import os
    import sqlite3

    from atproto_oauth.stores._protocols import Store

V = t.TypeVar('V')

_SCHEMA_VERSION: t.Final = 1
_SCHEMA: t.Final = (
    'CREATE TABLE oauth_state (key TEXT PRIMARY KEY, value BLOB NOT NULL, expires_at REAL NOT NULL)',
    'CREATE INDEX oauth_state_expires_at ON oauth_state (expires_at)',
    'CREATE TABLE oauth_session (key TEXT PRIMARY KEY, value BLOB NOT NULL)',
    'CREATE TABLE oauth_lock (key TEXT PRIMARY KEY, owner TEXT NOT NULL, expires_at REAL NOT NULL)',
)


class _StateStore:
    def __init__(self, database: Database, codec: Codec, ttl: float) -> None:
        self._database = database
        self._codec = codec
        self._ttl = ttl

    def get(self, key: str) -> t.Optional[t.Dict[str, t.Any]]:
        with self._database.connect() as connection:
            row = connection.execute(
                'SELECT value FROM oauth_state WHERE key = ? AND expires_at > ?', (key, time.time())
            ).fetchone()

        return None if row is None else self._codec.decode(row[0])

    def set(self, key: str, value: OAuthStateData) -> None:
        now = time.time()
        with self._database.write() as connection:
            connection.execute('DELETE FROM oauth_state WHERE expires_at <= ?', (now,))
            connection.execute(
                'INSERT OR REPLACE INTO oauth_state VALUES (?, ?, ?)', (key, self._codec.encode(value), now + self._ttl)
            )

    def delete(self, key: str) -> None:
        with self._database.write() as connection:
            connection.execute('DELETE FROM oauth_state WHERE key = ?', (key,))


class _SessionStore:
    def __init__(self, database: Database, codec: Codec) -> None:
        self._database = database
        self._codec = codec

    @staticmethod
    def _read(connection: 'sqlite3.Connection', key: str) -> t.Optional[bytes]:
        row = connection.execute('SELECT value FROM oauth_session WHERE key = ?', (key,)).fetchone()
        return None if row is None else row[0]

    @staticmethod
    def _write(connection: 'sqlite3.Connection', key: str, value: t.Optional[bytes]) -> None:
        if value is None:
            connection.execute('DELETE FROM oauth_session WHERE key = ?', (key,))
        else:
            connection.execute('INSERT OR REPLACE INTO oauth_session VALUES (?, ?)', (key, value))

    def get(self, key: str) -> t.Optional[t.Dict[str, t.Any]]:
        with self._database.connect() as connection:
            stored = self._read(connection, key)

        return None if stored is None else self._codec.decode(stored)

    def set(self, key: str, value: OAuthSessionData) -> None:
        with self._database.write() as connection:
            self._write(connection, key, self._codec.encode(value))

    def delete(self, key: str) -> None:
        with self._database.write() as connection:
            self._write(connection, key, None)

    def compare_and_set(self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        with self._database.write() as connection:
            stored = self._read(connection, key)
            if stored is None or not self._codec.is_session(stored, expected):
                return False

            self._write(connection, key, None if value is None else self._codec.encode(value))

        return True


class _Leases:
    def __init__(self, database: Database) -> None:
        self._database = database

    def _execute(self, statement: str, *args: t.Union[str, float]) -> bool:
        with self._database.write() as connection:
            return connection.execute(statement, args).rowcount == 1

    def acquire(self, key: str, owner: str, seconds: float) -> bool:
        with self._database.write() as connection:
            now = time.time()
            # a lease that ends too far in the future was written before the clock was set back
            cursor = connection.execute(
                'INSERT INTO oauth_lock VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE '
                'SET owner = excluded.owner, expires_at = excluded.expires_at '
                'WHERE expires_at NOT BETWEEN ? AND ?',
                (key, owner, now + seconds, now, now + 2 * seconds),
            )
            return cursor.rowcount == 1

    def renew(self, key: str, owner: str, seconds: float) -> bool:
        return self._execute(
            'UPDATE oauth_lock SET expires_at = ? WHERE key = ? AND owner = ?', time.time() + seconds, key, owner
        )

    def release(self, key: str, owner: str) -> bool:
        return self._execute('DELETE FROM oauth_lock WHERE key = ? AND owner = ?', key, owner)


class _AsyncStore(t.Generic[V]):
    def __init__(self, store: 'Store[V]') -> None:
        self._store = store

    async def get(self, key: str) -> t.Optional[t.Union[V, t.Dict[str, t.Any]]]:
        return await run_in_thread(self._store.get, key)

    async def set(self, key: str, value: V) -> None:
        await run_in_thread(self._store.set, key, value)

    async def delete(self, key: str) -> None:
        await run_in_thread(self._store.delete, key)


class _AsyncSessionStore(_AsyncStore[OAuthSessionData]):
    def __init__(self, store: _SessionStore) -> None:
        super().__init__(store)
        self._sessions = store

    async def compare_and_set(self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        return await run_in_thread(self._sessions.compare_and_set, key, expected, value)


class _AsyncLeases:
    def __init__(self, leases: _Leases) -> None:
        self._leases = leases

    async def acquire(self, key: str, owner: str, seconds: float) -> bool:
        return await run_in_thread(self._leases.acquire, key, owner, seconds)

    async def renew(self, key: str, owner: str, seconds: float) -> bool:
        return await run_in_thread(self._leases.renew, key, owner, seconds)

    async def release(self, key: str, owner: str) -> bool:
        return await run_in_thread(self._leases.release, key, owner)


class SQLiteStorage:
    """Sessions, authorization requests and the refresh lock in one SQLite file.

    Threads and processes of one machine can share the file. Give the client all three parts::

        storage = SQLiteStorage('oauth.sqlite3')
        client = OAuthClient(
            metadata, state_store=storage.states, session_store=storage.sessions, lock=storage.lock
        )

    Warning:
        Sessions hold tokens and private keys. A new file is readable by its owner only on POSIX systems;
        the permissions of an existing file are kept. Pass ``cipher`` to encrypt the values, and keep
        its key elsewhere. DIDs and the ``state`` of authorization requests are not encrypted.
        The file must be on a local disk and used for nothing else.

    Args:
        path: Path of the file. Created on first use.
        cipher: Encryption of the values, for example ``cryptography.fernet.Fernet``.
        state_ttl: Seconds an authorization request is kept for. At least the ``state_ttl`` of the client.
        lease: Seconds after which the lock of a crashed process is given to another one.
            Must be the same in all processes.
        lock_timeout: Seconds to wait for the lock before raising an error.

    Attributes:
        states: Storage of authorization requests in progress.
        sessions: Storage of sessions.
    """

    def __init__(
        self,
        path: t.Union[str, 'os.PathLike[str]'],
        *,
        cipher: t.Optional[Cipher] = None,
        state_ttl: float = DEFAULT_STATE_TTL,
        lease: float = DEFAULT_LEASE,
        lock_timeout: float = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        codec = Codec(cipher)
        # a refreshed token lost in a power failure is a lost session
        self._database = Database(path, _SCHEMA, _SCHEMA_VERSION, synchronous='FULL')
        self._leases = _Leases(self._database)
        self._lease = lease
        self._lock_timeout = lock_timeout
        self.states = _StateStore(self._database, codec, state_ttl)
        self.sessions = _SessionStore(self._database, codec)

    def lock(self, did: str) -> t.ContextManager[None]:
        """Lock the session of an account for every process that uses the file."""
        return hold_lease(self._leases, did, self._lease, self._lock_timeout)

    def close(self) -> None:
        """Close the file. The storage opens it again when it is used."""
        self._database.close()


class AsyncSQLiteStorage:
    """Asynchronous counterpart of :class:`SQLiteStorage`. Works with the file in threads."""

    def __init__(
        self,
        path: t.Union[str, 'os.PathLike[str]'],
        *,
        cipher: t.Optional[Cipher] = None,
        state_ttl: float = DEFAULT_STATE_TTL,
        lease: float = DEFAULT_LEASE,
        lock_timeout: float = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        self._storage = SQLiteStorage(path, cipher=cipher, state_ttl=state_ttl, lease=lease, lock_timeout=lock_timeout)
        self._leases = _AsyncLeases(self._storage._leases)
        self._lease = lease
        self._lock_timeout = lock_timeout
        self.states = _AsyncStore(self._storage.states)
        self.sessions = _AsyncSessionStore(self._storage.sessions)

    def lock(self, did: str) -> t.AsyncContextManager[None]:
        """Lock the session of an account for every process that uses the file."""
        return hold_lease_async(self._leases, did, self._lease, self._lock_timeout)

    async def close(self) -> None:
        """Close the file. The storage opens it again when it is used."""
        await run_in_thread(self._storage.close)
