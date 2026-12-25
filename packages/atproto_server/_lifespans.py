"""Lifespans of an asynchronous server."""

import asyncio
import contextlib
import logging
import typing as t

logger = logging.getLogger('atproto_server')

_Lifespan = t.Callable[[], t.AsyncIterator[None]]
_GeneratorFunction = t.Callable[[], t.AsyncGenerator[None, None]]


class LifespanRunner:
    """Starts lifespans once, however many callers need them."""

    def __init__(self) -> None:
        self._run: t.Optional[_Run] = None

    async def start(self, functions: t.Sequence[_Lifespan]) -> None:
        """Start the lifespans, or wait for a start that is under way. After a failure the next call tries again."""
        run = self._get_run()
        while run is not None and run.is_stopping:
            await run.wait_until_finished()
            run = self._get_run()

        if run is None:
            run = self._run = _Run(functions)

        await run.wait_until_started()

    async def stop(self) -> None:
        """Finish the lifespans that run, and wait for it."""
        run = self._get_run()
        if run is not None:
            await run.stop()

    def _get_run(self) -> 't.Optional[_Run]':
        return None if self._run is None or self._run.is_over else self._run


class _Run:
    """One run of lifespans in a task of its own.

    A lifespan may hold a task group, which must be left in the task that entered it. The caller that needs the
    lifespans first may also be a request, whose end must not end them.
    """

    def __init__(self, functions: t.Sequence[_Lifespan]) -> None:
        self.is_stopping = False
        self._functions = functions
        self._loop = asyncio.get_running_loop()
        self._started: asyncio.Future[None] = self._loop.create_future()
        self._stop_requested = asyncio.Event()
        self._task = self._loop.create_task(self._execute())

    @property
    def is_over(self) -> bool:
        return self._task.done() or self._loop.is_closed()

    async def wait_until_started(self) -> None:
        await asyncio.shield(self._started)

    async def wait_until_finished(self) -> None:
        await asyncio.wait({self._task})

    async def stop(self) -> None:
        self.is_stopping = True
        self._stop_requested.set()
        await asyncio.shield(self._task)

    async def _execute(self) -> None:
        try:
            async with contextlib.AsyncExitStack() as stack:
                for function in self._functions:
                    create_context = contextlib.asynccontextmanager(t.cast('_GeneratorFunction', function))
                    await stack.enter_async_context(create_context())

                self._started.set_result(None)
                # an event loop that closes cancels its tasks, and lifespans finish then too
                with contextlib.suppress(asyncio.CancelledError):
                    await self._stop_requested.wait()
        except asyncio.CancelledError:
            self._started.cancel()
            raise
        except Exception as e:
            if not self._started.done():
                self._started.set_exception(e)
            elif self.is_stopping:
                raise
            else:
                logger.exception('Lifespans ended before the server was stopped')
