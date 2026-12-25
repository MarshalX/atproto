"""Waiting with a limit."""

import asyncio
import sys
import typing as t

from atproto_core._tasks import wait_until_done

T = t.TypeVar('T')


async def _wait_for(awaitable: t.Awaitable[T], timeout: float) -> T:
    task = asyncio.ensure_future(awaitable)
    try:
        await asyncio.wait({task}, timeout=timeout)
        if task.done():
            return task.result()

        task.cancel()
        await asyncio.wait({task})
    except asyncio.CancelledError:
        task.cancel()
        await wait_until_done(task)
        raise
    finally:
        task.cancel()

    if task.cancelled():
        raise asyncio.TimeoutError

    return task.result()


async def wait_for(awaitable: t.Awaitable[T], timeout: t.Optional[float]) -> T:
    """Wait for a result, and cancel what produces it when the time is over.

    ``asyncio.wait_for`` before Python 3.12 ignores a cancellation that comes together with the result.

    Raises:
        :class:`asyncio.TimeoutError`: The result is not there in time.
    """
    if timeout is None or sys.version_info >= (3, 12):
        return await asyncio.wait_for(awaitable, timeout)

    return await _wait_for(awaitable, timeout)
