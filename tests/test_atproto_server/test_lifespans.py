import asyncio
import sys
import threading
import time
import typing as t
from concurrent.futures import ThreadPoolExecutor

import pytest
from atproto_server import AsyncXrpcServer, XrpcServer


def _create_async_server(events: t.List[str], failures: int = 0) -> AsyncXrpcServer:
    server = AsyncXrpcServer()

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        task = asyncio.current_task()
        events.append('starting')
        await asyncio.sleep(0.02)
        if events.count('starting') <= failures:
            raise RuntimeError('No database')

        events.append('started')
        yield
        events.append('stopping')
        await asyncio.sleep(0.02)
        assert asyncio.current_task() is task
        events.append('stopped')

    return server


def _create_sync_server(events: t.List[str], failures: int = 0) -> XrpcServer:
    server = XrpcServer()

    @server.lifespan
    def lifespan() -> t.Iterator[None]:
        events.append('starting')
        time.sleep(0.02)
        if events.count('starting') <= failures:
            raise RuntimeError('No database')

        events.append('started')
        yield
        events.append('stopping')
        time.sleep(0.02)
        events.append('stopped')

    return server


def _run_at_once(function: t.Callable[[], None], events: t.List[str], count: int = 4) -> t.List[t.List[str]]:
    """Call the function from several threads and get what had happened when each call returned."""
    barrier = threading.Barrier(count)

    def run() -> t.List[str]:
        barrier.wait(10)
        function()
        return list(events)

    with ThreadPoolExecutor(count) as executor:
        return [future.result() for future in [executor.submit(run) for _ in range(count)]]


START: t.Final = ['starting', 'started']
FULL_RUN: t.Final = [*START, 'stopping', 'stopped']


def test_concurrent_calls_of_a_sync_server_wait_for_the_first() -> None:
    events: t.List[str] = []
    server = _create_sync_server(events)

    assert _run_at_once(server.startup, events) == [START] * 4
    assert _run_at_once(server.shutdown, events) == [FULL_RUN] * 4

    server.startup()
    assert events == [*FULL_RUN, *START]


@pytest.mark.asyncio
async def test_concurrent_calls_of_an_async_server_wait_for_the_first() -> None:
    events: t.List[str] = []
    server = _create_async_server(events)

    async def observe(function: t.Callable[[], t.Awaitable[None]]) -> t.List[str]:
        await function()
        return list(events)

    assert await asyncio.gather(*(observe(server.startup) for _ in range(4))) == [START] * 4
    assert await asyncio.gather(*(observe(server.shutdown) for _ in range(4))) == [FULL_RUN] * 4

    await server.startup()
    await asyncio.gather(server.shutdown(), server.startup())
    assert events == [*FULL_RUN, *FULL_RUN, *START]
    await server.shutdown()


def test_failed_start_of_a_sync_server_is_tried_again() -> None:
    events: t.List[str] = []
    server = _create_sync_server(events, failures=1)

    with pytest.raises(RuntimeError, match='No database'):
        server.startup()

    server.shutdown()
    server.startup()
    assert events == ['starting', *START]


@pytest.mark.asyncio
async def test_failed_start_of_an_async_server_is_tried_again() -> None:
    events: t.List[str] = []
    server = _create_async_server(events, failures=1)

    results = await asyncio.gather(server.startup(), server.startup(), return_exceptions=True)
    assert [str(result) for result in results] == ['No database'] * 2

    await server.shutdown()
    await server.startup()
    assert events == ['starting', *START]
    await server.shutdown()


@pytest.mark.asyncio
async def test_stop_during_the_start_waits_for_it() -> None:
    events: t.List[str] = []
    server = _create_async_server(events)

    start = asyncio.ensure_future(server.startup())
    await asyncio.sleep(0)
    await server.shutdown()
    await start

    assert events == FULL_RUN


@pytest.mark.asyncio
async def test_cancelled_caller_does_not_stop_the_start() -> None:
    events: t.List[str] = []
    server = _create_async_server(events)

    first, second = asyncio.ensure_future(server.startup()), asyncio.ensure_future(server.startup())
    await asyncio.sleep(0)
    first.cancel()
    await second

    assert first.cancelled()
    assert events == START
    await server.shutdown()


@pytest.mark.asyncio
async def test_failure_at_the_end_reaches_the_caller() -> None:
    server = AsyncXrpcServer()

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        yield
        raise RuntimeError('Not saved')

    await server.startup()
    with pytest.raises(RuntimeError, match='Not saved'):
        await server.shutdown()

    await server.shutdown()


@pytest.mark.skipif(sys.version_info < (3, 11), reason='No task groups')
@pytest.mark.asyncio
async def test_crash_of_a_worker_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    server = AsyncXrpcServer()
    asyncio_module: t.Any = asyncio

    async def work() -> None:
        raise RuntimeError('No connection')

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        async with asyncio_module.TaskGroup() as group:
            group.create_task(work())
            yield

    await server.startup()
    await asyncio.sleep(0.05)
    (record,) = caplog.records
    assert record.getMessage() == 'Lifespans ended before the server was stopped'
    assert record.exc_info is not None
    assert 'No connection' in repr(record.exc_info[1])

    await server.shutdown()
    assert len(caplog.records) == 1


def test_lifespans_end_with_their_event_loop() -> None:
    events: t.List[str] = []
    server = _create_async_server(events)

    asyncio.run(server.startup())
    assert events == FULL_RUN

    asyncio.run(server.startup())
    assert events == [*FULL_RUN, *FULL_RUN]
