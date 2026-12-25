import asyncio
import contextvars
import typing as t
from concurrent.futures import Executor

from atproto_core._effects import refuse_stop_iteration

_T = t.TypeVar('_T')

_END: t.Final = object()


async def yield_to_others() -> None:
    """Give other requests a turn between two steps that may never wait."""
    await asyncio.sleep(0)


async def iterate_in_thread(items: t.Iterable[_T], executor: t.Optional[Executor] = None) -> t.AsyncIterator[_T]:
    """Iterate over a blocking iterable without blocking the event loop.

    Args:
        items: Iterable to run. It is closed at the end.
        executor: Where to run it. The default executor of the event loop by default.
    """
    loop = asyncio.get_running_loop()
    iterator = iter(items)
    step: t.Optional[asyncio.Future[object]] = None

    def take() -> object:
        return next(iterator, _END)

    try:
        while True:
            step = loop.run_in_executor(executor, contextvars.copy_context().run, take)
            item = await asyncio.shield(step)
            if item is _END:
                return

            yield t.cast('_T', item)
    finally:
        # a thread cannot be interrupted, and a generator cannot be closed while it runs
        if step is not None and not step.done():
            await asyncio.wait({step})

        close = getattr(iterator, 'close', None)
        if close is not None:
            await loop.run_in_executor(executor, refuse_stop_iteration, close)
        if step is not None:
            step.result()
