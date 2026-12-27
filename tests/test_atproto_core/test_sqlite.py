import asyncio
import multiprocessing
import os
import sqlite3
import stat
import sys
import threading
import typing as t
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from atproto_core._sqlite import Database, run_in_thread

_SCHEMA = ('CREATE TABLE item (value TEXT)', 'CREATE INDEX item_value ON item (value)')


def _add(database: Database, value: str) -> None:
    with database.write() as connection:
        connection.execute('INSERT INTO item VALUES (?)', (value,))


def _get_items(database: Database) -> t.List[str]:
    with database.connect() as connection:
        return [value for (value,) in connection.execute('SELECT value FROM item ORDER BY value')]


def _get_pragma(database: Database, name: str) -> object:
    with database.connect() as connection:
        value: object = connection.execute(f'PRAGMA {name}').fetchone()[0]
        return value


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / 'items.sqlite3'


@pytest.fixture
def database(path: Path) -> t.Iterator[Database]:
    database = Database(path, _SCHEMA, 3)
    yield database
    database.close()


def test_file_is_created_on_first_use(path: Path, database: Database) -> None:
    assert not path.exists()
    assert _get_items(database) == []
    assert _get_pragma(database, 'user_version') == 3


def test_readers_do_not_wait_for_a_writer(path: Path, database: Database) -> None:
    _add(database, 'a')
    assert _get_pragma(database, 'journal_mode') == 'wal'

    other = Database(path, _SCHEMA, 3)
    with database.write() as connection:
        connection.execute("INSERT INTO item VALUES ('b')")
        assert _get_items(other) == ['a']

    assert _get_items(other) == ['a', 'b']
    other.close()


@pytest.mark.parametrize(('synchronous', 'value'), [('NORMAL', 1), ('FULL', 2)])
def test_synchronous_mode(path: Path, synchronous: t.Literal['FULL', 'NORMAL'], value: int) -> None:
    database = Database(path, _SCHEMA, 3, synchronous)

    assert _get_pragma(database, 'synchronous') == value
    database.close()


@pytest.mark.skipif(os.name != 'posix', reason='POSIX permissions')
def test_files_are_private(path: Path, database: Database) -> None:
    _add(database, 'a')

    modes = {file.name: stat.S_IMODE(file.stat().st_mode) for file in path.parent.iterdir()}
    assert modes == dict.fromkeys(['items.sqlite3', 'items.sqlite3-wal', 'items.sqlite3-shm'], 0o600)


@pytest.mark.skipif(os.name != 'posix', reason='POSIX permissions')
def test_permissions_of_an_existing_file_are_kept(path: Path, database: Database) -> None:
    path.touch()
    path.chmod(0o640)
    _add(database, 'a')

    assert stat.S_IMODE(path.stat().st_mode) == 0o640


def test_another_schema_is_refused(path: Path, database: Database) -> None:
    connection = sqlite3.connect(path)
    connection.execute('PRAGMA user_version = 7')
    connection.close()

    with pytest.raises(ValueError, match='has schema version 7, expected 3'):
        _get_items(database)


def test_incomplete_schema_is_not_kept(path: Path, database: Database) -> None:
    broken = Database(path, (*_SCHEMA, 'CREATE NONSENSE'), 3)
    with pytest.raises(sqlite3.OperationalError):
        _get_items(broken)

    assert _get_items(database) == []


def test_failed_write_is_rolled_back(database: Database) -> None:
    with pytest.raises(LookupError), database.write() as connection:
        connection.execute("INSERT INTO item VALUES ('lost')")
        raise LookupError

    _add(database, 'a')
    assert _get_items(database) == ['a']


def test_file_is_shared_by_threads_and_opens_again_after_close(path: Path, database: Database) -> None:
    databases = [database, Database(path, _SCHEMA, 3)]
    values = [f'{index:02}' for index in range(40)]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(_add, databases * 20, values))

    for each in databases:
        each.close()
        assert _get_items(each) == values
        each.close()


@pytest.mark.skipif(sys.platform in {'win32', 'darwin'}, reason='SQLite of macOS crashes in forked processes')
@pytest.mark.filterwarnings('ignore::DeprecationWarning')
def test_both_sides_of_a_fork_can_use_the_file(database: Database) -> None:
    _add(database, 'before')
    process = multiprocessing.get_context('fork').Process(target=_add, args=(database, 'child'))
    process.start()
    process.join(30)

    assert process.exitcode == 0
    _add(database, 'parent')
    assert _get_items(database) == ['before', 'child', 'parent']


@pytest.mark.asyncio
async def test_cancelled_call_waits_for_the_thread() -> None:
    started, finish = threading.Event(), threading.Event()
    events: t.List[str] = []

    def work() -> None:
        started.set()
        finish.wait()
        events.append('done')

    task = asyncio.ensure_future(run_in_thread(work))
    await asyncio.to_thread(started.wait)
    task.cancel()
    await asyncio.sleep(0.05)
    is_done = task.done()
    finish.set()
    assert not is_done
    with pytest.raises(asyncio.CancelledError):
        await task

    assert events == ['done']


@pytest.mark.asyncio
async def test_result_and_error_of_the_thread() -> None:
    assert await run_in_thread(int, '5') == 5
    with pytest.raises(ValueError, match='invalid literal'):
        await run_in_thread(int, 'x')


@pytest.mark.asyncio
async def test_call_that_is_cancelled_twice_waits_for_the_thread() -> None:
    started, go_on = threading.Event(), threading.Event()
    ended: t.List[bool] = []

    def work() -> None:
        started.set()
        ended.append(go_on.wait())
        raise RuntimeError('nobody reads this')

    task = asyncio.ensure_future(run_in_thread(work))
    await asyncio.to_thread(started.wait)
    for _ in range(2):
        task.cancel()
        await asyncio.sleep(0.01)

    is_done = task.done()
    go_on.set()
    assert not is_done
    await asyncio.wait({task})
    assert task.cancelled()
    assert ended == [True]
