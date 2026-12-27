import asyncio
import threading
import time

import pytest

from tests.clock import Clock, skip_time


def test_sleep_moves_the_clock(clock: Clock) -> None:
    started_at, monotonic = time.time(), time.monotonic()
    time.sleep(3600)
    clock.advance(1)

    assert time.time() - started_at == 3601
    assert time.monotonic() - monotonic == 3601


@pytest.mark.asyncio
async def test_event_loop_moves_the_clock_to_its_next_timer(clock: Clock) -> None:
    started_at = clock.monotonic()
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(asyncio.sleep(3600), 60)

    assert clock.monotonic() - started_at == pytest.approx(60)


def test_timers_wait_for_a_running_thread(clock: Clock) -> None:
    can_finish = threading.Event()
    started_at = clock.monotonic()

    def work() -> float:
        can_finish.wait()
        return clock.monotonic()

    async def scenario() -> float:
        thread = asyncio.ensure_future(asyncio.to_thread(work))
        timer = asyncio.ensure_future(asyncio.sleep(3600))
        asyncio.get_running_loop().call_soon(can_finish.set)
        finished_at = await thread
        await timer
        return finished_at

    assert asyncio.run(scenario()) == started_at
    assert clock.monotonic() - started_at == pytest.approx(3600)


@pytest.mark.asyncio
async def test_skipped_time_ends_a_timeout() -> None:
    waiting = asyncio.ensure_future(asyncio.wait_for(asyncio.Event().wait(), 3600))
    await asyncio.sleep(0)
    skip_time(3600)

    with pytest.raises(asyncio.TimeoutError):
        await waiting
