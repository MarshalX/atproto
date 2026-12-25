import asyncio
import threading
import typing as t
from pathlib import Path

import httpx
import pytest
from atproto_repo import CreateRecord, RepoWriter
from atproto_repo.sync import SQLiteSyncState
from atproto_repo.sync._hosts import Hosts, backoff

from .repo_builder import COLLECTION, DID, PRIVATE_KEY, commit_event, post
from .tracker_harness import AsyncDriver, SyncDriver, World, did_document

_OTHER = 'did:plc:aaaaaaaaaaaaaaaaaaaaaaaa'


def _commits(did: str, count: int) -> t.List[t.Any]:
    writer = RepoWriter(did, PRIVATE_KEY)
    return [
        commit_event(writer.apply([CreateRecord(COLLECTION, f'r{index}', post(str(index)))])) for index in range(count)
    ]


@pytest.fixture
def world() -> World:
    world = World()
    world.documents[_OTHER] = did_document(_OTHER)
    return world


def _run(driver: AsyncDriver, coroutine: t.Coroutine[t.Any, t.Any, t.Any]) -> None:
    try:
        driver._loop.run_until_complete(asyncio.wait_for(coroutine, 20))
    finally:
        driver.close()


def test_events_of_one_repository_wait_for_each_other(world: World, tmp_path: Path) -> None:
    driver = AsyncDriver(world, SQLiteSyncState(tmp_path / 'sync.db'))
    seen: t.List[str] = []

    async def handle(event: t.Any) -> None:
        async with driver.tracker.track(event) as changes:
            await asyncio.sleep(0.001)
            seen.extend(change.rkey for change in changes if hasattr(change, 'rkey'))

    async def scenario() -> None:
        await asyncio.gather(*(handle(event) for event in _commits(DID, 10)))

    _run(driver, scenario())

    assert seen == [f'r{index}' for index in range(10)]
    assert driver.stats.applied == 10
    assert not driver.tracker._flows._locks


def test_slow_handler_holds_back_only_its_repository(world: World) -> None:
    driver = AsyncDriver(world, None)

    async def scenario() -> None:
        release = asyncio.Event()

        async def slow() -> None:
            async with driver.tracker.track(_commits(DID, 1)[0]):
                await release.wait()

        task = asyncio.ensure_future(slow())
        await asyncio.sleep(0)
        async with driver.tracker.track(_commits(_OTHER, 1)[0]) as changes:
            assert len(changes) == 1

        assert not task.done()
        release.set()
        await task

    _run(driver, scenario())


def test_events_do_not_wait_for_a_download(world: World) -> None:
    driver = AsyncDriver(world, None, on_unknown='backfill')
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, 'a', post('a'))])

    async def scenario() -> None:
        started, release = asyncio.Event(), asyncio.Event()

        async def respond(request: httpx.Request) -> httpx.Response:
            content = writer.export()
            started.set()
            await release.wait()
            return httpx.Response(200, content=content)

        driver.tracker._http._client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        fetch = asyncio.ensure_future(driver._synchronize(DID, False))
        await started.wait()

        event = commit_event(writer.apply([CreateRecord(COLLECTION, 'b', post('b'))]))
        assert await asyncio.wait_for(driver._track(event, False), 5) == []
        assert await driver._synchronize(DID, False) == []
        assert await driver.tracker.get_due() == []

        release.set()
        assert [getattr(change, 'rkey', None) for change in await fetch] == ['a', 'b']

    _run(driver, scenario())


def test_cancelled_download_can_start_again(world: World) -> None:
    driver = AsyncDriver(world, None, on_unknown='backfill')

    async def scenario() -> None:
        started = asyncio.Event()

        async def hang(request: httpx.Request) -> httpx.Response:
            started.set()
            await asyncio.Event().wait()
            raise AssertionError

        driver.tracker._http._client = httpx.AsyncClient(transport=httpx.MockTransport(hang))
        fetch = asyncio.ensure_future(driver._synchronize(DID, False))
        await started.wait()
        fetch.cancel()
        with pytest.raises(asyncio.CancelledError):
            await fetch

        assert await driver.tracker.get_due() == [DID]
        assert not driver.tracker._flows._locks

    _run(driver, scenario())


def test_threads_follow_different_repositories(world: World, tmp_path: Path) -> None:
    driver = SyncDriver(world, SQLiteSyncState(tmp_path / 'sync.db'))
    errors: t.List[BaseException] = []

    def follow(did: str) -> None:
        try:
            for event in _commits(did, 10):
                assert len(driver.track(event)) == 1
        except BaseException as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=follow, args=(did,)) for did in (DID, _OTHER)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    driver.close()
    assert errors == []
    assert driver.stats.applied == 20


def test_host_has_a_limited_number_of_slots() -> None:
    hosts = Hosts(max_per_host=2)

    assert [hosts.enter('https://a.test') for _ in range(3)] == [0.0, 0.0, 1.0]
    assert hosts.enter('https://b.test') == 0.0

    hosts.leave('https://a.test')
    assert hosts.enter('https://a.test') == 0.0


def test_failures_in_a_row_make_the_wait_longer() -> None:
    assert [backoff(failures, 10.0) for failures in (1, 2, 3)] == [10.0, 20.0, 40.0]
    assert backoff(1000, 10.0) == 3600.0
