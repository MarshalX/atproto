import asyncio
import typing as t

import pytest
from atproto_core import _timeouts

pytestmark = pytest.mark.usefixtures('clock')

WaitFor = t.Callable[[t.Awaitable[str], float], t.Awaitable[str]]


@pytest.fixture(params=[_timeouts.wait_for, _timeouts._wait_for], ids=['public', 'before-3.12'])
def wait_for(request: pytest.FixtureRequest) -> WaitFor:
    return t.cast('WaitFor', request.param)


async def _finish_after(turns: int) -> str:
    for _ in range(turns):
        await asyncio.sleep(0)

    return 'done'


@pytest.mark.asyncio
async def test_result_and_failure(wait_for: WaitFor) -> None:
    async def fail() -> str:
        raise KeyError('a')

    assert await wait_for(_finish_after(2), 5) == 'done'
    with pytest.raises(KeyError):
        await wait_for(fail(), 5)


@pytest.mark.asyncio
async def test_late_work_is_cancelled(wait_for: WaitFor) -> None:
    events: t.List[str] = []

    async def work() -> str:
        try:
            await asyncio.sleep(60)
        finally:
            await asyncio.sleep(0)
            events.append('cleaned up')

        return 'late'

    with pytest.raises(asyncio.TimeoutError):
        await wait_for(work(), 0.01)

    assert events == ['cleaned up']


@pytest.mark.asyncio
@pytest.mark.parametrize('work_turns', range(4))
@pytest.mark.parametrize('turns', range(1, 9))
async def test_cancellation_is_never_lost(wait_for: WaitFor, turns: int, work_turns: int) -> None:
    async def wait() -> str:
        await wait_for(_finish_after(work_turns), 5)
        await asyncio.sleep(60)
        return 'kept running'

    task = asyncio.ensure_future(wait())
    for _ in range(turns):
        await asyncio.sleep(0)

    task.cancel()
    await asyncio.wait({task}, timeout=5)
    assert task.cancelled()


@pytest.mark.asyncio
async def test_cancellation_reaches_the_work(wait_for: WaitFor) -> None:
    events: t.List[str] = []

    async def work() -> str:
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            events.append('cancelled')
            raise

        return 'late'

    task = asyncio.ensure_future(wait_for(work(), 60))
    await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    await asyncio.sleep(0)
    assert events == ['cancelled']


@pytest.mark.asyncio
@pytest.mark.parametrize('cancellations', [1, 2])
async def test_cancelled_caller_waits_for_the_cleanup(wait_for: WaitFor, cancellations: int) -> None:
    events: t.List[str] = []

    async def work() -> str:
        try:
            await asyncio.sleep(60)
        finally:
            await asyncio.wait({asyncio.ensure_future(_finish_after(5))})
            events.append('cleaned up')

        return 'late'

    task = asyncio.ensure_future(wait_for(work(), 60))
    await asyncio.sleep(0.01)
    task.cancel()
    if cancellations == 2 and wait_for is _timeouts._wait_for:
        await asyncio.sleep(0)
        task.cancel()

    await asyncio.wait({task})
    assert task.cancelled()
    assert events == ['cleaned up']
