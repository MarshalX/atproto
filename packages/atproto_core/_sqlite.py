"""SQLite files shared by threads and processes."""

import asyncio
import contextlib
import os
import threading
import typing as t
import weakref

import typing_extensions as te

from atproto_core._tasks import wait_until_done

if t.TYPE_CHECKING:
    import sqlite3

P = te.ParamSpec('P')
T = t.TypeVar('T')

_BUSY_TIMEOUT: t.Final = 10.0


def _get_version(connection: 'sqlite3.Connection') -> int:
    version: int = connection.execute('PRAGMA user_version').fetchone()[0]
    return version


@contextlib.contextmanager
def _transaction(connection: 'sqlite3.Connection') -> t.Generator[None, None, None]:
    try:
        connection.execute('BEGIN IMMEDIATE')
        yield
        connection.execute('COMMIT')
    except BaseException:
        connection.rollback()
        raise


class Database:
    """One connection used by one thread at a time. The file is created and opened on first use.

    Args:
        path: Path of the file.
        schema: Statements that create the tables.
        version: Version of the schema, at least 1.
        synchronous: `FULL` keeps every transaction after a power failure, `NORMAL` may lose the last ones.
    """

    def __init__(
        self,
        path: t.Union[str, 'os.PathLike[str]'],
        schema: t.Sequence[str],
        version: int,
        synchronous: t.Literal['FULL', 'NORMAL'] = 'FULL',
    ) -> None:
        self._path = os.path.abspath(os.fspath(path))
        self._schema = schema
        self._version = version
        self._synchronous = synchronous

        self._lock = threading.Lock()
        self._connection: t.Optional[sqlite3.Connection] = None
        _databases.add(self)

    @contextlib.contextmanager
    def connect(self) -> t.Generator['sqlite3.Connection', None, None]:
        with self._lock:
            if self._connection is None:
                self._connection = self._open()

            yield self._connection

    @contextlib.contextmanager
    def write(self) -> t.Generator['sqlite3.Connection', None, None]:
        with self.connect() as connection, _transaction(connection):
            yield connection

    def close(self) -> None:
        with self._lock:
            self._disconnect()

    def suspend(self) -> None:
        """Close the connection and let nobody open it until :meth:`resume`."""
        self._lock.acquire()
        self._disconnect()

    def resume(self) -> None:
        self._lock.release()

    def _disconnect(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _open(self) -> 'sqlite3.Connection':
        # imported on use: some builds of Python come without it
        import sqlite3

        # SQLite gives its other files the permissions of this one
        with contextlib.suppress(FileExistsError):
            os.close(os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))

        connection = sqlite3.connect(self._path, timeout=_BUSY_TIMEOUT, isolation_level=None, check_same_thread=False)
        try:
            self._create_schema(connection)
            # both journal modes work, and switching fails while another process uses the file
            with contextlib.suppress(sqlite3.OperationalError):
                connection.execute('PRAGMA journal_mode = WAL')

            connection.execute(f'PRAGMA synchronous = {self._synchronous}')
        except BaseException:
            connection.close()
            raise

        return connection

    def _create_schema(self, connection: 'sqlite3.Connection') -> None:
        if _get_version(connection) == self._version:
            return

        with _transaction(connection):
            version = _get_version(connection)
            if version == 0:
                for statement in self._schema:
                    connection.execute(statement)

                connection.execute(f'PRAGMA user_version = {self._version}')
            elif version != self._version:
                raise ValueError(
                    f'{self._path!r} has schema version {version}, expected {self._version}. '
                    'It belongs to another application or to a newer version of this library'
                )


_databases: 'weakref.WeakSet[Database]' = weakref.WeakSet()
_suspended: t.List[Database] = []


def _suspend_databases() -> None:
    for database in list(_databases):
        database.suspend()
        _suspended.append(database)


def _resume_databases() -> None:
    while _suspended:
        _suspended.pop().resume()


# a connection that both sides of a fork hold can corrupt the file, even when only one of them uses it
if hasattr(os, 'register_at_fork'):
    os.register_at_fork(before=_suspend_databases, after_in_parent=_resume_databases, after_in_child=_resume_databases)


async def run_in_thread(func: t.Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    """Run a function in a thread. A cancelled call still waits for the function to end."""
    task = asyncio.ensure_future(asyncio.to_thread(func, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # the thread can not be stopped, and cleaning up must not overtake it
        await wait_until_done(task)
        raise
