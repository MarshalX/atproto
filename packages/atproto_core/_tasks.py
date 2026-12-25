"""Tasks that outlive a cancellation."""

import asyncio
import contextlib
import typing as t

import anyio


async def wait_until_done(task: 'asyncio.Future[t.Any]') -> None:
    """Wait for a task to end, whatever its outcome, even when the caller is cancelled again meanwhile."""
    # a cancelled scope would interrupt every wait
    with anyio.CancelScope(shield=True):
        while not task.done():
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.wait({task})

    if not task.cancelled():
        # nobody else asks for an error, which asyncio would report
        task.exception()
