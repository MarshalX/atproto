import asyncio
import contextlib
import tracemalloc
import typing as t

import pytest
from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcResponse
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.asgi import _RequestBody, send_response

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import returning

Message = t.MutableMapping[str, t.Any]


async def _let_others_run() -> None:
    """Let other tasks go on until they wait. Short sleeps of Windows may end after a single turn."""
    for _ in range(100):
        await asyncio.sleep(0)


class _Source:
    """Body that nothing but an explicit call closes."""

    def __init__(self) -> None:
        self.is_closed = False

    def __aiter__(self) -> t.AsyncIterator[bytes]:
        return self

    async def __anext__(self) -> bytes:
        return b'part'

    async def aclose(self) -> None:
        self.is_closed = True


@pytest.mark.parametrize('path', ['/nope', '/xrpc'])
def test_head_outside_of_xrpc_has_no_body(path: str) -> None:
    def call(method: str) -> t.List[Message]:
        sent: t.List[Message] = []

        async def receive() -> Message:
            return {'type': 'http.request', 'body': b'', 'more_body': False}

        async def send(message: Message) -> None:
            sent.append(message)

        scope: Message = {'type': 'http', 'method': method, 'path': path, 'headers': []}
        asyncio.run(AsyncXrpcServer().asgi()(scope, receive, send))
        return sent

    (start, body), (full_start, full_body) = call('HEAD'), call('GET')

    assert start == full_start
    assert (b'content-length', str(len(full_body['body'])).encode()) in start['headers']
    assert body['body'] == b''


def test_failure_of_sending_closes_the_source() -> None:
    source = _Source()

    async def send(message: Message) -> None:
        if message['type'] == 'http.response.body':
            raise ConnectionResetError

    with pytest.raises(ConnectionResetError):
        asyncio.run(send_response(XrpcResponse(body=source), send))

    assert source.is_closed


async def _call(app: t.Any) -> int:
    statuses: t.List[int] = []
    messages: t.List[Message] = [{'type': 'http.request', 'body': b'', 'more_body': False}]

    async def receive() -> Message:
        if not messages:
            await asyncio.sleep(60)

        return messages.pop()

    async def send(message: Message) -> None:
        if message['type'] == 'http.response.start':
            statuses.append(message['status'])

    scope: t.Dict[str, t.Any] = {'type': 'http', 'method': 'GET', 'path': '/xrpc/com.example.ping', 'headers': []}
    await app(scope, receive, send)
    return statuses[0]


def _create_server(events: t.List[str]) -> AsyncXrpcServer:
    server = AsyncXrpcServer()
    server.add(lexicons.PING, returning({'message': ''}))

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        events.append('starting')
        await asyncio.sleep(0.01)
        if len(events) == 1:
            raise RuntimeError('No database')
        events.append('started')
        yield
        events.append('stopped')

    return server


@pytest.mark.asyncio
async def test_first_request_starts_lifespans_without_the_lifespan_protocol() -> None:
    events: t.List[str] = []
    app = _create_server(events).asgi()

    with pytest.raises(RuntimeError, match='No database'):
        await _call(app)

    assert await asyncio.gather(*(_call(app) for _ in range(3))) == [200] * 3
    assert events == ['starting', 'starting', 'started']


@pytest.mark.asyncio
async def test_requests_do_not_restart_what_the_lifespan_protocol_stopped() -> None:
    events = ['earlier']
    app = _create_server(events).asgi()
    messages = iter([{'type': 'lifespan.startup'}, {'type': 'lifespan.shutdown'}])

    async def receive() -> Message:
        return next(messages)

    async def send(_: Message) -> None: ...

    await app({'type': 'lifespan'}, receive, send)
    assert await _call(app) == 200
    assert events == ['earlier', 'starting', 'started', 'stopped']


def test_failure_of_the_request_body_closes_the_response() -> None:
    source = _Source()

    async def answer(request: XrpcRequest) -> XrpcResponse:
        with contextlib.suppress(InvalidRequestError):
            await t.cast('t.Awaitable[bytes]', request.read_chunk())

        return XrpcResponse(body=source)

    async def receive() -> Message:
        raise OverflowError

    async def send(_: Message) -> None: ...

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    scope: Message = {'type': 'http', 'method': 'POST', 'path': '/route', 'headers': []}
    with pytest.raises(OverflowError):
        asyncio.run(server.asgi()(scope, receive, send))

    assert source.is_closed


def _give_and_repeat(first: t.Sequence[Message], ending: t.Union[Message, Exception]) -> t.Any:
    messages = list(first)

    async def receive() -> Message:
        if messages:
            return messages.pop(0)
        if isinstance(ending, Exception):
            raise ending
        return ending

    return receive


_REQUEST: t.Final[Message] = {'type': 'http.request', 'body': b'abc', 'more_body': False}


@pytest.mark.parametrize('ending', [_REQUEST, RuntimeError('No more body')])
@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_middleware_that_goes_on_after_the_body_does_not_end_the_exchange(
    method: str, ending: t.Union[Message, Exception]
) -> None:
    statuses: t.List[int] = []
    first = [_REQUEST] if method == 'POST' else []

    async def answer(request: XrpcRequest) -> XrpcResponse:
        await t.cast('t.Awaitable[bytes]', request.read_chunk())
        await asyncio.wait_for(asyncio.sleep(0.02), 5)
        return XrpcResponse()

    async def send(message: Message) -> None:
        if message['type'] == 'http.response.start':
            statuses.append(message['status'])

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    scope: Message = {'type': 'http', 'method': method, 'path': '/route', 'headers': []}
    asyncio.run(server.asgi()(scope, _give_and_repeat(first, ending), send))

    assert statuses == [200]


def _pipe(read: bool, events: t.List[object]) -> AsyncXrpcServer:
    async def answer(request: XrpcRequest) -> XrpcResponse:
        async def stream() -> t.AsyncIterator[bytes]:
            try:
                yield b'first'
                await asyncio.sleep(0.02)
                while read:
                    chunk = await t.cast('t.Awaitable[bytes]', request.read_chunk())
                    events.append(chunk)
                    if not chunk:
                        return
                await asyncio.sleep(60)
            finally:
                events.append('closed')

        return XrpcResponse(body=stream())

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    return server


def _run_pipe(server: AsyncXrpcServer, messages: t.List[Message]) -> None:
    async def receive() -> Message:
        if not messages:
            await asyncio.sleep(60)
        return messages.pop(0)

    async def send(_: Message) -> None: ...

    scope: Message = {'type': 'http', 'method': 'POST', 'path': '/route', 'headers': []}
    asyncio.run(asyncio.wait_for(server.asgi()(scope, receive, send), 5))


def test_disconnect_ends_an_answer_that_does_not_read_the_body() -> None:
    events: t.List[object] = []
    _run_pipe(_pipe(False, events), [_REQUEST, {'type': 'http.disconnect'}])

    assert events == ['closed']


def test_disconnect_after_a_body_that_is_read_during_the_answer() -> None:
    events: t.List[object] = []
    receivers = [0, 0]
    chunk = b'a' * 300_000
    count = 8

    async def answer(request: XrpcRequest) -> XrpcResponse:
        async def stream() -> t.AsyncIterator[bytes]:
            yield b'first'
            await _let_others_run()
            events.append(count - len(messages))
            size = 0
            while size < count * len(chunk):
                size += len(await t.cast('t.Awaitable[bytes]', request.read_chunk()))
            events.append(await t.cast('t.Awaitable[bytes]', request.read_chunk()))
            await asyncio.sleep(60)

        return XrpcResponse(body=stream())

    messages: t.List[Message] = [
        {'type': 'http.request', 'body': chunk, 'more_body': number < count - 1} for number in range(count)
    ]

    async def receive() -> Message:
        receivers[0] += 1
        receivers[1] = max(receivers)
        await asyncio.sleep(0)
        receivers[0] -= 1
        return messages.pop(0) if messages else {'type': 'http.disconnect'}

    async def send(_: Message) -> None: ...

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    scope: Message = {'type': 'http', 'method': 'POST', 'path': '/route', 'headers': []}
    asyncio.run(asyncio.wait_for(server.asgi()(scope, receive, send), 5))

    assert events == [4, b'']
    assert receivers == [0, 1]


def test_disconnect_after_an_unread_body_in_parts() -> None:
    events: t.List[object] = []
    parts: t.List[Message] = [{'type': 'http.request', 'body': b'a' * 60_000, 'more_body': True} for _ in range(5)]
    _run_pipe(_pipe(False, events), [*parts, _REQUEST, {'type': 'http.disconnect'}])

    assert events == ['closed']


@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_endless_empty_parts_do_not_hold_the_event_loop(method: str) -> None:
    async def answer(request: XrpcRequest) -> XrpcResponse:
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(t.cast('t.Awaitable[bytes]', request.read_chunk()), 0.02)
        await asyncio.sleep(0.02)
        return XrpcResponse()

    async def send(_: Message) -> None: ...

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    scope: Message = {'type': 'http', 'method': method, 'path': '/route', 'headers': []}
    part: Message = {'type': 'http.request', 'body': b'', 'more_body': True}
    asyncio.run(server.asgi()(scope, _give_and_repeat([], part), send))


@pytest.mark.parametrize('leaves', [False, True])
def test_request_is_cancelled_only_if_the_client_leaves(leaves: bool) -> None:
    requests: t.List[XrpcRequest] = []

    async def stream() -> t.AsyncIterator[bytes]:
        yield b'first'
        await asyncio.sleep(60 if leaves else 0)

    async def answer(request: XrpcRequest) -> XrpcResponse:
        requests.append(request)
        return XrpcResponse(body=stream())

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    scope: Message = {'type': 'http', 'method': 'GET', 'path': '/route', 'headers': []}

    async def receive() -> Message:
        await asyncio.sleep(0.01)
        return {'type': 'http.disconnect'}

    async def send(_: Message) -> None: ...

    asyncio.run(asyncio.wait_for(server.asgi()(scope, receive, send), 5))
    assert requests[0].cancelled == leaves


def test_body_that_is_read_during_the_answer_is_complete() -> None:
    events: t.List[object] = []
    parts: t.List[Message] = [{'type': 'http.request', 'body': body, 'more_body': True} for body in (b'a', b'b', b'')]
    _run_pipe(_pipe(True, events), [*parts, _REQUEST])

    assert b''.join(t.cast('t.List[bytes]', events[:-1])) == b'ababc'
    assert events[-2:] == [b'', 'closed']


def test_failure_of_a_body_that_is_read_during_the_answer_reaches_its_reader() -> None:
    events: t.List[object] = []

    async def send(_: Message) -> None: ...

    scope: Message = {'type': 'http', 'method': 'POST', 'path': '/route', 'headers': []}
    part: Message = {'type': 'http.request', 'body': b'a', 'more_body': True}
    results: t.List[t.Any] = [part, OverflowError()]

    async def receive() -> Message:
        if not results:
            await asyncio.sleep(60)
        result = results.pop(0)
        if isinstance(result, Exception):
            raise result
        return t.cast('Message', result)

    with pytest.raises(InvalidRequestError):
        asyncio.run(asyncio.wait_for(_pipe(True, events).asgi()(scope, receive, send), 5))

    assert events == [b'a', 'closed']


def test_chunked_body_of_a_query_is_refused() -> None:
    statuses: t.List[int] = []

    async def send(message: Message) -> None:
        if message['type'] == 'http.response.start':
            statuses.append(message['status'])

    server = AsyncXrpcServer()
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='')))
    headers = [(b'transfer-encoding', b'chunked')]
    scope: Message = {'type': 'http', 'method': 'GET', 'path': '/xrpc/com.example.ping', 'headers': headers}
    asyncio.run(server.asgi()(scope, _give_and_repeat([_REQUEST], _REQUEST), send))

    assert statuses == [400]


def _create_queue() -> t.Tuple['asyncio.Queue[Message]', t.Any]:
    queue: asyncio.Queue[Message] = asyncio.Queue()
    return queue, queue.get


@pytest.mark.asyncio
async def test_disconnect_that_the_reader_gets_ends_the_answer() -> None:
    queue, receive = _create_queue()
    is_closed = asyncio.Event()

    async def answer(request: XrpcRequest) -> XrpcResponse:
        with contextlib.suppress(InvalidRequestError):
            while await t.cast('t.Awaitable[bytes]', request.read_chunk()):
                pass

        async def stream() -> t.AsyncIterator[bytes]:
            try:
                while True:
                    yield b'part'
                    await asyncio.sleep(0.01)
            finally:
                is_closed.set()

        return XrpcResponse(body=stream())

    async def send(_: Message) -> None: ...

    server = AsyncXrpcServer()
    server.http_routes['/route'] = answer
    queue.put_nowait({'type': 'http.request', 'body': b'a', 'more_body': True})
    queue.put_nowait({'type': 'http.disconnect'})
    scope: Message = {'type': 'http', 'method': 'POST', 'path': '/route', 'headers': []}
    await asyncio.wait_for(server.asgi()(scope, receive, send), 5)

    assert is_closed.is_set()


@pytest.mark.asyncio
@pytest.mark.parametrize('is_gone', [False, True])
async def test_second_reader_gets_the_same_end(is_gone: bool) -> None:
    queue, receive = _create_queue()
    body = _RequestBody({'method': 'POST', 'headers': []}, receive)
    readers = [asyncio.ensure_future(body.read_chunk()) for _ in range(2)]
    await asyncio.sleep(0)
    queue.put_nowait({'type': 'http.disconnect'} if is_gone else {'type': 'http.request'})
    results = await asyncio.wait_for(asyncio.gather(*readers, return_exceptions=True), 5)

    assert [type(result) for result in results] == [InvalidRequestError if is_gone else bytes] * 2


@pytest.mark.asyncio
async def test_reader_that_is_cancelled_loses_nothing() -> None:
    queue, receive = _create_queue()
    body = _RequestBody({'method': 'POST', 'headers': []}, receive)
    received = b''
    for turns in range(6):
        reader = asyncio.ensure_future(body.read_chunk())
        await asyncio.sleep(0)
        queue.put_nowait({'type': 'http.request', 'body': b'%d' % turns, 'more_body': turns < 5})
        for _ in range(turns):
            await asyncio.sleep(0)

        reader.cancel()
        (result,) = await asyncio.gather(reader, return_exceptions=True)
        received += result if isinstance(result, bytes) else b''

    while chunk := await asyncio.wait_for(body.read_chunk(), 5):
        received += chunk

    assert received == b'012345'


@pytest.mark.asyncio
async def test_empty_messages_that_nobody_reads_take_no_memory() -> None:
    async def receive() -> Message:
        return {'type': 'http.request', 'body': b'', 'more_body': True}

    body = _RequestBody({'method': 'POST', 'headers': []}, receive)
    body.watch()
    watcher = asyncio.ensure_future(body.wait_for_disconnect())
    tracemalloc.start()
    try:
        for _ in range(5000):
            await asyncio.sleep(0)

        assert tracemalloc.get_traced_memory()[1] < 100_000
    finally:
        tracemalloc.stop()
        watcher.cancel()


def _start_watching(method: str, *messages: Message) -> t.Tuple[_RequestBody, 'asyncio.Queue[Message]', t.Any]:
    queue, receive = _create_queue()
    for message in messages:
        queue.put_nowait(message)

    body = _RequestBody({'method': method, 'headers': []}, receive)
    return body, queue, asyncio.ensure_future(body.wait_for_disconnect())


def _create_part(size: int, more_body: bool = True) -> Message:
    return {'type': 'http.request', 'body': b'a' * size, 'more_body': more_body}


_DISCONNECT: t.Final[Message] = {'type': 'http.disconnect'}


@pytest.mark.asyncio
async def test_unread_body_waits_for_room_after_every_read() -> None:
    parts = [_create_part(700_000) for _ in range(6)]
    body, queue, watcher = _start_watching('POST', *parts, _DISCONNECT)
    body.watch()
    for left in (5, 3, 1):
        await _let_others_run()
        assert queue.qsize() == left
        assert not watcher.done()
        assert len(await body.read_chunk()) == 1_400_000

    await asyncio.wait_for(watcher, 5)


@pytest.mark.asyncio
async def test_disconnect_after_a_complete_large_body_is_seen() -> None:
    body, _, watcher = _start_watching('POST', _create_part(2_000_000, more_body=False), _DISCONNECT)
    body.watch()
    await asyncio.wait_for(watcher, 5)

    assert len(await body.read_chunk()) == 2_000_000
    assert await body.read_chunk() == b''


@pytest.mark.asyncio
async def test_disconnect_after_the_end_does_not_break_the_body() -> None:
    body, queue, watcher = _start_watching('POST')
    reader = asyncio.ensure_future(body.read_chunk())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    body.watch()
    await asyncio.sleep(0.01)
    queue.put_nowait(_create_part(0, more_body=False))
    queue.put_nowait(_DISCONNECT)
    await asyncio.wait_for(watcher, 5)

    assert await asyncio.wait_for(reader, 5) == b''
    assert await body.read_chunk() == b''


@pytest.mark.asyncio
async def test_body_that_is_read_is_watched() -> None:
    body, _, watcher = _start_watching('POST', _create_part(3, more_body=False), _DISCONNECT)

    assert await body.read_chunk() == b'aaa'
    await asyncio.wait_for(watcher, 5)


@pytest.mark.asyncio
async def test_unannounced_body_does_not_hide_the_disconnect() -> None:
    body, _, watcher = _start_watching('GET', *[_create_part(700_000) for _ in range(3)], _DISCONNECT)
    await asyncio.wait_for(watcher, 5)

    assert await body.read_chunk() == b''


@pytest.mark.asyncio
async def test_complete_answer_does_not_take_an_unread_body() -> None:
    queue, receive = _create_queue()
    queue.put_nowait(_create_part(3))

    async def refuse(_: XrpcRequest) -> XrpcResponse:
        return XrpcResponse(413, body=b'no')

    async def send(_: Message) -> None:
        await asyncio.sleep(0.01)

    server = AsyncXrpcServer()
    server.http_routes['/route'] = refuse
    scope: Message = {'type': 'http', 'method': 'POST', 'path': '/route', 'headers': []}
    await asyncio.wait_for(server.asgi()(scope, receive, send), 5)

    assert queue.qsize() == 1
