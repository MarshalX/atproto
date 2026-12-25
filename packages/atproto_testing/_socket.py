"""ASGI server on a real socket, in a thread of its own."""

import contextlib
import importlib
import socket
import threading
import time
import typing as t

_START_TIMEOUT: t.Final = 30.0
_POLL_INTERVAL: t.Final = 0.01
_SHUTDOWN_TIMEOUT: t.Final = 1


@contextlib.contextmanager
def run_in_thread(app: t.Callable[..., t.Any], listener: socket.socket) -> t.Generator[None, None, None]:
    """Serve an application with ``uvicorn`` until the end of the block.

    Raises:
        :class:`RuntimeError`: ``uvicorn`` is not installed or does not start.
    """
    try:
        uvicorn: t.Any = importlib.import_module('uvicorn')
    except ModuleNotFoundError as e:
        raise RuntimeError('A real socket needs uvicorn. Run: pip install uvicorn') from e

    config = uvicorn.Config(app, log_level='warning', timeout_graceful_shutdown=_SHUTDOWN_TIMEOUT)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    thread.start()
    try:
        _wait_until_started(server, thread)
        yield
    finally:
        server.should_exit = True
        thread.join()


def _wait_until_started(server: t.Any, thread: threading.Thread) -> None:
    deadline = time.monotonic() + _START_TIMEOUT
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError('The server did not start')

        time.sleep(_POLL_INTERVAL)
