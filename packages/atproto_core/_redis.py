"""Clients of Redis made from a URL."""

import asyncio
import importlib
import threading
import typing as t


def _import(name: str) -> t.Any:
    try:
        return importlib.import_module(name)
    except ImportError as e:
        raise ImportError('Redis storage needs the "redis" package: pip install "atproto[redis]"') from e


def connect(url: str, **options: t.Any) -> t.Any:
    """Create a client. It connects on first use.

    Raises:
        :class:`ImportError`: The ``redis`` package is not installed.
        :class:`ValueError`: The URL is not valid.
    """
    return _import('redis').from_url(url, **options)


def connect_async(url: str, **options: t.Any) -> t.Any:
    """Create a client that can be made before the event loop runs. Raises the same errors as :func:`connect`."""
    # an asynchronous client can not be made without a loop on Python 3.9, and this one checks the URL
    connect(url, **options)
    return _LoopClients(_import('redis.asyncio'), url, options)


class _LoopClients:
    """One client per event loop, as connections and, on Python 3.9, the lock of their pool belong to a loop."""

    def __init__(self, redis: t.Any, url: str, options: t.Dict[str, t.Any]) -> None:
        self._redis = redis
        self._url = url
        self._options = options
        self._guard = threading.Lock()
        self._clients: t.Dict[asyncio.AbstractEventLoop, t.Any] = {}

    def __getattr__(self, name: str) -> t.Any:
        """Get a command of the client of the running loop."""
        return getattr(self._get_client(), name)

    def _get_client(self) -> t.Any:
        loop = asyncio.get_running_loop()
        with self._guard:
            if loop not in self._clients:
                self._clients = {other: client for other, client in self._clients.items() if not other.is_closed()}
                self._clients[loop] = self._redis.from_url(self._url, **self._options)

            return self._clients[loop]

    async def aclose(self) -> None:
        """Close the client of the running loop. The next command makes another one."""
        with self._guard:
            client = self._clients.pop(asyncio.get_running_loop(), None)

        if client is not None:
            await client.aclose()
