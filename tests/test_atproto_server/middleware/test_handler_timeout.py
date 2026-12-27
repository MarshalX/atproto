import asyncio
import time
import typing as t
from types import SimpleNamespace

import pytest
from atproto_server import Context, Limits
from atproto_server.middleware import Metrics

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import make_request, read_json
from tests.test_atproto_server.middleware.helpers import create_server, read_all, send

pytestmark = pytest.mark.usefixtures('clock')

WAIT: t.Final = 'com.example.wait'
FAST: t.Final = Limits(handler_timeout=0.05)
GENEROUS: t.Final = Limits(handler_timeout=2)


def _wait(ctx: Context[t.Any]) -> t.Dict[str, str]:
    give_up_at = time.monotonic() + 30
    while not ctx.cancelled and time.monotonic() < give_up_at:
        time.sleep(0.005)

    return {'message': 'partial'}


def test_synchronous_handler_learns_that_it_is_late(is_async: bool) -> None:
    errors: t.List[Exception] = []

    def on_error(error: Exception, _: t.Optional[Context[t.Any]]) -> None:
        errors.append(error)

    server = create_server(is_async, on_error=on_error)
    noticed: t.List[bool] = []

    def wait(ctx: Context[t.Any]) -> t.Dict[str, str]:
        result = _wait(ctx)
        noticed.append(ctx.cancelled)
        return result

    server.add(lexicons.WAIT, wait, limits=FAST)

    response = send(server, WAIT)
    assert response.status == 504
    assert read_json(response) == {'error': 'UpstreamTimeout', 'message': 'Method took too long'}
    assert noticed == [True]
    assert len(errors) == 1


def test_asynchronous_handler_is_cancelled() -> None:
    events: t.List[str] = []

    async def wait(_: Context[t.Any]) -> t.Dict[str, str]:
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            events.append('cancelled')
            raise
        return {}

    server = create_server(True, limits=FAST)
    server.middleware(Metrics(lambda call: events.append(str(call.status))))
    server.add(lexicons.WAIT, wait)
    assert send(server, WAIT).status == 504
    assert events == ['cancelled', '504']


def test_timeout_inside_of_a_handler_is_its_own_failure() -> None:
    async def wait(_: Context[t.Any]) -> t.Dict[str, str]:
        raise asyncio.TimeoutError

    server = create_server(True, limits=Limits(handler_timeout=5))
    server.add(lexicons.WAIT, wait)
    assert send(server, WAIT).status == 500


def test_stream_of_a_sync_server_is_not_limited() -> None:
    cancelled: t.List[bool] = []

    def download(_: object, ctx: Context[t.Any]) -> t.Iterator[bytes]:
        yield b'one'
        time.sleep(2.1)
        cancelled.append(ctx.cancelled)
        yield b'two'

    server = create_server(False, limits=GENEROUS)
    server.add(lexicons.DOWNLOAD, download)
    assert read_all(send(server, 'com.example.download', 'kind=a')) == b'onetwo'
    assert cancelled == [False]


@pytest.mark.asyncio
async def test_stream_of_an_async_server_is_not_limited() -> None:
    cancelled: t.List[bool] = []

    async def download(_: object, ctx: Context[t.Any]) -> t.AsyncIterator[bytes]:
        yield b'one'
        await asyncio.sleep(2.1)
        cancelled.append(ctx.cancelled)
        yield b'two'

    server = create_server(True, limits=GENEROUS)
    server.add(lexicons.DOWNLOAD, download)
    response = await t.cast('t.Any', server).handle(make_request('com.example.download', 'kind=a', is_async=True))
    assert b''.join([chunk async for chunk in response.aiter_body()]) == b'onetwo'
    assert cancelled == [False]


def test_partial_result_is_not_sent_when_the_handler_notices_first(
    is_async: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    def notice(ctx: Context[t.Any]) -> t.Dict[str, str]:
        monkeypatch.setattr('atproto_server.context.time', SimpleNamespace(monotonic=lambda: float('inf')))
        assert ctx.cancelled
        return {'message': 'partial'}

    server = create_server(is_async, limits=Limits(handler_timeout=30))
    server.add(lexicons.WAIT, notice)
    assert send(server, WAIT).status == 504
