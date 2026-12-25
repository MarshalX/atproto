"""Event loop in a thread, for frameworks that are neither ASGI nor WSGI."""

import asyncio
import contextlib
import threading
import typing as t

_TIMEOUT: t.Final = 10


@contextlib.contextmanager
def serve_in_loop(create_listener: t.Callable[[], t.AsyncContextManager[int]]) -> t.Generator[str, None, None]:
    """Run a server in the background.

    Args:
        create_listener: Creates the context of a running server, which gives its port.
    """
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=_run, args=(loop,), daemon=True)
    thread.start()
    listener = create_listener()
    try:
        port = asyncio.run_coroutine_threadsafe(listener.__aenter__(), loop).result(_TIMEOUT)
        try:
            yield f'http://127.0.0.1:{port}'
        finally:
            asyncio.run_coroutine_threadsafe(listener.__aexit__(None, None, None), loop).result(_TIMEOUT)
    finally:
        asyncio.run_coroutine_threadsafe(_cancel_tasks(), loop).result(_TIMEOUT)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(_TIMEOUT)
        loop.close()


def _run(loop: asyncio.AbstractEventLoop) -> None:
    asyncio.set_event_loop(loop)
    loop.run_forever()


async def _cancel_tasks() -> None:
    tasks = asyncio.all_tasks() - {asyncio.current_task()}
    for task in tasks:
        task.cancel()

    await asyncio.gather(*tasks, return_exceptions=True)
