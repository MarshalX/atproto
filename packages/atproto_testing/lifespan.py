"""Lifespans of a server in tests."""

import contextlib
import typing as t

from atproto_server.async_server import AsyncXrpcServer
from atproto_server.server import XrpcServer


@t.overload
def run_lifespans(server: XrpcServer[t.Any]) -> t.ContextManager[None]: ...


@t.overload
def run_lifespans(server: AsyncXrpcServer[t.Any]) -> t.AsyncContextManager[None]: ...


def run_lifespans(
    server: t.Union[XrpcServer[t.Any], AsyncXrpcServer[t.Any]],
) -> t.Union[t.ContextManager[None], t.AsyncContextManager[None]]:
    """Start the lifespans of a server and finish them at the end of the block.

    Use ``with`` for a synchronous server and ``async with`` for an asynchronous one. Clients never do it by
    themselves, so any number of them can share one started server.

    Args:
        server: Server whose handlers depend on its lifespans.
    """
    return _run_async(server) if isinstance(server, AsyncXrpcServer) else _run(server)


@contextlib.contextmanager
def _run(server: XrpcServer[t.Any]) -> t.Generator[None, None, None]:
    server.startup()
    try:
        yield
    finally:
        server.shutdown()


@contextlib.asynccontextmanager
async def _run_async(server: AsyncXrpcServer[t.Any]) -> t.AsyncGenerator[None, None]:
    await server.startup()
    try:
        yield
    finally:
        await server.shutdown()
