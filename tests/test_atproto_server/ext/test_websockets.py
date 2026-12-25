import asyncio
import functools
import gc
import typing as t

import pytest
from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext import websockets
from websockets.asyncio.client import connect

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import returning


class _SlowAuth(AsyncAuth[str]):
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()

    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        self.started.set()
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            self.cancelled.set()
            raise

        return 'late'


@pytest.mark.asyncio
@pytest.mark.parametrize('is_server_stopped', [True, False])
async def test_abandoned_handshake_is_cancelled(is_server_stopped: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    auth = _SlowAuth()
    server = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE_JSON, returning(iter(())), auth=auth)
    if not is_server_stopped:
        monkeypatch.setattr(websockets, 'serve', functools.partial(websockets.serve, open_timeout=0.2))

    async with websockets.start_server(server, '127.0.0.1', 0) as listener:
        port = next(iter(listener.sockets)).getsockname()[1]
        url = f'ws://127.0.0.1:{port}/xrpc/com.example.subscribeJson'
        client = asyncio.ensure_future(connect(url, open_timeout=30).__aenter__())
        await asyncio.wait_for(auth.started.wait(), 20)
        if not is_server_stopped:
            await asyncio.wait_for(auth.cancelled.wait(), 20)

    assert auth.cancelled.is_set()
    assert isinstance((await asyncio.gather(client, return_exceptions=True))[0], Exception)


@pytest.mark.asyncio
async def test_failure_before_the_decision_refuses_the_handshake(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fail(*_: object) -> None:
        raise RuntimeError

    server = XrpcServer()
    monkeypatch.setattr(server, 'connect', fail)
    async with websockets.start_server(server, '127.0.0.1', 0) as listener:
        port = next(iter(listener.sockets)).getsockname()[1]
        with pytest.raises(Exception, match='500'):
            await connect(f'ws://127.0.0.1:{port}/xrpc/com.example.subscribe').__aenter__()


@pytest.mark.asyncio
async def test_client_that_leaves_in_the_handshake_is_not_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(websockets, '_HANDSHAKE_TIMEOUT', 0.05)
    reports: t.List[str] = []
    asyncio.get_running_loop().set_exception_handler(lambda _, context: reports.append(context['message']))

    listener = websockets._Listener(AsyncXrpcServer(), '/xrpc')
    call = asyncio.ensure_future(websockets._Socket(t.cast('t.Any', None)).accept(None))
    call.add_done_callback(functools.partial(listener._forget, t.cast('t.Any', None)))
    await asyncio.wait({call})
    await asyncio.sleep(0)
    del call
    gc.collect()

    assert reports == []
