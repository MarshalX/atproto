import asyncio
import gc
import json
import threading
import time
import typing as t
import weakref

import pytest
import typing_extensions as te
from atproto_client.models.data_model import to_data_model
from atproto_core.cid import CID
from atproto_server import AsyncCallNext, AsyncXrpcServer, Context, Limits, XrpcResponse, XrpcServer
from atproto_server._pipeline import Subscribing
from atproto_server.subscriptions import Frame, _close_late, encode_message
from atproto_subscription.frames import ErrorFrame
from atproto_subscription.frames import Frame as SubscriptionFrame

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, make_request, returning


class _StalledSocket:
    """Client that stops reading after a number of messages."""

    def __init__(self, capacity: int, is_error_read: bool = False) -> None:
        self._capacity = capacity
        self._is_error_read = is_error_read
        self.frames: t.List[Frame] = []
        self.ending: t.Optional[t.Tuple[int, str]] = None

    async def accept(self, subprotocol: t.Optional[str]) -> None: ...

    async def reject(self, response: XrpcResponse) -> None: ...

    async def send(self, frame: Frame) -> None:
        assert isinstance(frame, bytes)
        is_error = isinstance(SubscriptionFrame.from_bytes(frame), ErrorFrame)
        if len(self.frames) >= self._capacity and not (is_error and self._is_error_read):
            await asyncio.sleep(60)

        self.frames.append(frame)

    async def receive(self) -> t.Optional[Frame]:
        await asyncio.sleep(60)
        return None

    async def close(self, code: int, reason: str) -> None:
        self.ending = (code, reason)


def _connect(server: AnyServer, socket: _StalledSocket) -> None:
    request = make_request('com.example.subscribe', 'kind=a', is_async=server.is_async)
    asyncio.run(server.connect(request, socket))


@pytest.mark.usefixtures('clock')
@pytest.mark.parametrize('is_error_read', [True, False])
def test_reader_that_stalls_at_the_end_is_too_slow(is_error_read: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_server.subscriptions._FAREWELL_TIMEOUT', 0.1)
    server = AsyncXrpcServer(limits=Limits(stream_timeout=0.1))

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        for seq in range(10):
            yield lexicons.Event(seq=seq)

    server.add(lexicons.SUBSCRIBE, subscribe)
    socket = _StalledSocket(2, is_error_read)
    _connect(server, socket)

    assert socket.ending == (1008, 'ConsumerTooSlow')
    assert len(socket.frames) == (3 if is_error_read else 2)


class _BusySocket(_StalledSocket):
    """Client that reads at once, behind an event loop that something else holds."""

    def __init__(self, pause: float) -> None:
        super().__init__(100)
        self._pause = pause

    @te.override
    async def send(self, frame: Frame) -> None:
        if len(self.frames) == 1:
            asyncio.get_running_loop().call_later(0.01, time.sleep, self._pause)
            await asyncio.sleep(0.05)
            # a real socket also needs several turns of the loop to go on
            for _ in range(5):
                await asyncio.sleep(0)

        await super().send(frame)


@pytest.mark.usefixtures('clock')
@pytest.mark.parametrize('count', [2, 5])
def test_pause_of_the_event_loop_does_not_drop_a_consumer(count: int) -> None:
    server = AsyncXrpcServer(limits=Limits(stream_timeout=0.5, stream_buffer=1))

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        for seq in range(count):
            yield lexicons.Event(seq=seq)

    server.add(lexicons.SUBSCRIBE, subscribe)
    socket = _BusySocket(pause=0.8)
    _connect(server, socket)

    assert socket.ending == (1000, '')
    assert len(socket.frames) == count


def test_source_that_never_waits_does_not_delay_messages() -> None:
    server = AsyncXrpcServer()
    socket = _StalledSocket(1_000)
    delays: t.List[int] = []

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        for seq in range(1_000):
            delays.append(seq - len(socket.frames))
            yield lexicons.Event(seq=seq)

    server.add(lexicons.SUBSCRIBE, subscribe)
    _connect(server, socket)

    assert max(delays) < 10


def test_subscribers_do_not_share_threads() -> None:
    server = XrpcServer()
    names: t.List[str] = []

    def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[lexicons.Event]:
        names.append(threading.current_thread().name)
        yield lexicons.Event(seq=1)

    server.add(lexicons.SUBSCRIBE, subscribe)

    async def connect() -> str:
        await server.connect(make_request('com.example.subscribe', 'kind=a'), _StalledSocket(10))
        return await asyncio.to_thread(lambda: threading.current_thread().name)

    shared_name = asyncio.run(connect())
    assert names[0].rpartition('_')[0] != shared_name.rpartition('_')[0]


class _Messages(t.AsyncIterator[lexicons.Event]):
    def __init__(self) -> None:
        self.is_closed = False

    async def __anext__(self) -> lexicons.Event:
        raise StopAsyncIteration

    async def aclose(self) -> None:
        self.is_closed = True


class _GoneSocket(_StalledSocket):
    @te.override
    async def accept(self, subprotocol: t.Optional[str]) -> None:
        raise ConnectionResetError


def test_failure_of_the_handshake_closes_messages() -> None:
    messages = _Messages()

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        return messages

    server = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE, t.cast('t.Any', subscribe))
    with pytest.raises(ConnectionResetError):
        _connect(server, _GoneSocket(0))

    assert messages.is_closed


class _RefusingSocket(_StalledSocket):
    @te.override
    async def reject(self, response: XrpcResponse) -> None:
        raise ConnectionResetError


def test_refusal_that_is_not_sent_is_closed() -> None:
    body = _Body()
    server = AsyncXrpcServer()

    @server.middleware
    async def refuse(ctx: Context[object], call_next: AsyncCallNext) -> XrpcResponse:
        return XrpcResponse(403, body=body)

    server.add(lexicons.SUBSCRIBE, returning(_Messages()))
    with pytest.raises(ConnectionResetError):
        _connect(server, _RefusingSocket(0))

    assert body.is_closed


class _Body(t.AsyncIterator[bytes]):
    def __init__(self) -> None:
        self.is_closed = False

    async def __anext__(self) -> bytes:
        raise StopAsyncIteration

    async def aclose(self) -> None:
        self.is_closed = True


def _count_to(count: int) -> t.Any:
    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        for seq in range(count):
            yield lexicons.Event(seq=seq)

    return subscribe


class _SteadySocket(_StalledSocket):
    """Client that takes a message at regular intervals, and may say something itself."""

    def __init__(self, interval: float, speaks_after: float = 60) -> None:
        super().__init__(1_000)
        self._interval = interval
        self._speaks_after = speaks_after

    @te.override
    async def send(self, frame: Frame) -> None:
        await asyncio.sleep(self._interval)
        await super().send(frame)

    @te.override
    async def receive(self) -> t.Optional[Frame]:
        await asyncio.sleep(self._speaks_after)
        return b'message'


@pytest.mark.usefixtures('clock')
@pytest.mark.parametrize('buffer_size', [100, 1_000_000])
def test_steady_reader_is_not_too_slow(buffer_size: int) -> None:
    server = AsyncXrpcServer(limits=Limits(stream_timeout=0.5, stream_buffer=buffer_size))
    server.add(lexicons.SUBSCRIBE, _count_to(20))
    socket = _SteadySocket(0.05)
    _connect(server, socket)

    assert socket.ending == (1000, '')
    assert len(socket.frames) == 20


@pytest.mark.usefixtures('clock')
def test_message_of_the_client_is_refused_while_the_end_is_sent() -> None:
    server = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE, _count_to(20))
    socket = _SteadySocket(0.05, speaks_after=0.12)
    _connect(server, socket)

    assert socket.ending == (1003, 'InvalidRequest')
    assert isinstance(SubscriptionFrame.from_bytes(t.cast('bytes', socket.frames[-1])), ErrorFrame)


def test_full_buffer_is_sent_without_holding_the_event_loop() -> None:
    turns = [0]

    class Socket(_StalledSocket):
        @te.override
        async def send(self, frame: Frame) -> None:
            if not self.frames:
                await asyncio.sleep(0.2)
                asyncio.get_running_loop().call_soon(self._count)
            await super().send(frame)

        def _count(self) -> None:
            turns.append(len(self.frames))
            asyncio.get_running_loop().call_soon(self._count)

    server = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE, _count_to(300))
    socket = Socket(1_000)
    _connect(server, socket)

    assert len(socket.frames) == 300
    assert max(later - earlier for earlier, later in zip(turns, turns[1:])) < 10


@pytest.mark.parametrize('server_type', [XrpcServer, AsyncXrpcServer])
def test_messages_of_an_abandoned_handshake_are_closed(server_type: t.Type[AnyServer]) -> None:
    is_started, is_abandoned, is_closed = threading.Event(), threading.Event(), threading.Event()
    seen: t.List[bool] = []

    class Messages(t.Iterator[lexicons.Event]):
        def __next__(self) -> lexicons.Event:
            raise StopIteration

        def close(self) -> None:
            is_closed.set()

    def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[lexicons.Event]:
        is_started.set()
        is_abandoned.wait()
        seen.append(ctx.cancelled)
        return Messages()

    server: t.Any = server_type()
    server.add(lexicons.SUBSCRIBE, subscribe)

    async def abandon() -> bool:
        request = make_request('com.example.subscribe', 'kind=a', is_async=server.is_async)
        connection = asyncio.ensure_future(server.connect(request, _StalledSocket(1)))
        await asyncio.to_thread(is_started.wait)
        connection.cancel()
        await asyncio.gather(connection, return_exceptions=True)
        is_abandoned.set()
        return await asyncio.to_thread(is_closed.wait)

    assert asyncio.run(abandon())
    assert seen == [True]


def test_buffer_stays_bounded_while_a_slow_reader_moves() -> None:
    server = AsyncXrpcServer(limits=Limits(stream_buffer=100))
    socket = _SteadySocket(0.005)
    waiting: t.List[int] = []

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        for seq in range(50):
            waiting.append(seq - len(socket.frames))
            yield lexicons.Event(seq=seq)

    server.add(lexicons.SUBSCRIBE, subscribe)
    _connect(server, socket)

    frame_size = max(len(frame) for frame in socket.frames)
    assert len(socket.frames) == 50
    assert max(waiting) <= 100 // (frame_size - 2) + 1


@pytest.mark.parametrize('turns', range(12))
@pytest.mark.asyncio
async def test_handshake_cancelled_at_any_moment_closes_its_messages(turns: int) -> None:
    made: t.List[_Messages] = []

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> _Messages:
        await asyncio.sleep(0)
        made.append(_Messages())
        return made[0]

    server: t.Any = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE, subscribe)
    request = make_request('com.example.subscribe', 'kind=a', is_async=True)
    connection = asyncio.ensure_future(server.connect(request, _StalledSocket(1)))
    for _ in range(turns):
        await asyncio.sleep(0)

    connection.cancel()
    await asyncio.gather(connection, return_exceptions=True)
    for _ in range(5):
        await asyncio.sleep(0)

    assert all(messages.is_closed for messages in made)


@pytest.mark.asyncio
async def test_late_messages_are_closed_although_nobody_waits_for_it() -> None:
    closed: t.List[bool] = []
    waiters: t.List[t.Callable[[], t.Optional[asyncio.Future[None]]]] = []

    class SlowMessages(_Messages):
        @te.override
        async def aclose(self) -> None:
            waiter: asyncio.Future[None] = asyncio.get_running_loop().create_future()
            waiters.append(weakref.ref(waiter))
            await waiter
            closed.append(True)

    def abandon() -> None:
        opening: asyncio.Future[t.Union[XrpcResponse, Subscribing]] = asyncio.get_running_loop().create_future()
        opening.set_result(Subscribing(SlowMessages(), t.cast('t.Any', None), Limits()))
        _close_late(opening)

    abandon()
    await asyncio.sleep(0.01)
    gc.collect()
    waiter = waiters[0]()
    assert waiter is not None

    waiter.set_result(None)
    await asyncio.sleep(0.01)
    assert closed == [True]


@pytest.mark.asyncio
async def test_abandoned_handshake_stops_its_asynchronous_handler() -> None:
    events: t.List[str] = []
    is_started = asyncio.Event()

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> _Messages:
        is_started.set()
        try:
            await asyncio.sleep(60)
        finally:
            events.append('stopped')
        return _Messages()

    server: t.Any = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE, subscribe)
    request = make_request('com.example.subscribe', 'kind=a', is_async=True)
    connection = asyncio.ensure_future(server.connect(request, _StalledSocket(1)))
    await is_started.wait()
    connection.cancel()
    await asyncio.gather(connection, return_exceptions=True)

    assert events == ['stopped']


_CID: t.Final = CID.decode('bafyreidfayvfuwqa7qlnopdjiqrxzs6blmoeu4rujcjtnci5beludirz2a')


def test_dictionary_with_links_and_bytes_is_encoded() -> None:
    message = {'$type': 'com.example.call#a', 'link': _CID, 'data': b'hello', 'raw': [b'\xff'], 'event': _EVENT}
    text = encode_message(message, 'com.example.call', 'xrpc.v1.json')
    frame = encode_message(message, 'com.example.call', 'xrpc.v0.cbor')

    assert json.loads(text)['payload'] == {
        '$type': 'com.example.call#a',
        'link': {'$link': str(_CID)},
        'data': {'$bytes': 'aGVsbG8'},
        'raw': [{'$bytes': '/w'}],
        'event': to_data_model(_EVENT),
    }
    assert isinstance(frame, bytes)
    assert t.cast('t.Any', SubscriptionFrame.from_bytes(frame)).body == {
        'link': _CID,
        'data': b'hello',
        'raw': [b'\xff'],
        'event': to_data_model(_EVENT),
    }
    assert message['$type'] == 'com.example.call#a'


_EVENT: t.Final = lexicons.Event(seq=1)


class _LeavingSocket(_StalledSocket):
    """Client that leaves after its first message."""

    def __init__(self) -> None:
        super().__init__(1_000)
        self._is_served = asyncio.Event()

    @te.override
    async def send(self, frame: Frame) -> None:
        await super().send(frame)
        self._is_served.set()

    @te.override
    async def receive(self) -> t.Optional[Frame]:
        await self._is_served.wait()
        return None


@pytest.mark.parametrize('kind', ['sync', 'checking', 'async'])
@pytest.mark.asyncio
async def test_failure_after_the_client_left_is_reported(kind: str) -> None:
    seen: t.List[str] = []

    def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[lexicons.Event]:
        try:
            while True:
                yield _EVENT
                time.sleep(0.001)
        finally:
            raise RuntimeError('Failed to clean up')

    def subscribe_checking(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[lexicons.Event]:
        yield _EVENT
        while not ctx.cancelled:
            time.sleep(0.001)

        raise RuntimeError('Failed to clean up')

    async def subscribe_async(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        try:
            while True:
                yield _EVENT
                await asyncio.sleep(0.001)
        finally:
            raise RuntimeError('Failed to clean up')

    server: t.Any = AsyncXrpcServer(on_error=lambda error, _: seen.append(str(error)))
    handlers: t.Dict[str, t.Any] = {'sync': subscribe, 'checking': subscribe_checking, 'async': subscribe_async}
    server.add(lexicons.SUBSCRIBE, handlers[kind])
    request = make_request('com.example.subscribe', 'kind=a', is_async=True)
    await server.connect(request, _LeavingSocket())

    assert seen == ['Failed to clean up']


@pytest.mark.asyncio
async def test_failure_of_messages_is_reported_once() -> None:
    seen: t.List[str] = []

    async def subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        yield _EVENT
        raise RuntimeError('Broken')

    server: t.Any = AsyncXrpcServer(on_error=lambda error, _: seen.append(str(error)))
    server.add(lexicons.SUBSCRIBE, subscribe)
    socket = _StalledSocket(10)
    await server.connect(make_request('com.example.subscribe', 'kind=a', is_async=True), socket)

    assert socket.ending == (1011, 'InternalServerError')
    assert seen == ['Broken']
