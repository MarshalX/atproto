"""Every body that a server produced is closed, whatever becomes of the response."""

import asyncio
import contextlib
import functools
import gc
import threading
import typing as t

import pytest
import typing_extensions as te
from atproto_lexicon.method import Query
from atproto_server import AsyncXrpcServer, Context, Limits, Reply, XrpcRequest, XrpcResponse, XrpcServer
from atproto_server._bodies import ProducedBodies
from atproto_server._pipeline import Subscribing, open_subscription_flow
from atproto_server.http import AsyncResponseStream, ResponseStream

from tests.clock import skip_time
from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, call, failing, make_request, returning

_DOWNLOAD: t.Final = 'com.example.download'
_WAIT: t.Final = 'com.example.wait'
_QUERY: t.Final = 'kind=a'
_PATH: t.Final = '/file'
_TIMEOUT: t.Final = 60.0

_IMAGE: t.Final = lexicons.LexiconModule(
    Query[None, bytes]('com.example.image', output_ref=bytes, output_encoding='image/png')
)

BOTH = pytest.mark.parametrize('is_async', [False, True], ids=['sync', 'async'])


class Body:
    """Records when it is closed. Nothing but an explicit call closes it."""

    def __init__(self, chunks: t.Sequence[bytes] = (b'one', b'two')) -> None:
        self.chunks = list(chunks)
        self.closed = 0
        self.is_closed = threading.Event()

    def close(self) -> None:
        self.closed += 1
        self.is_closed.set()


class SyncBody(Body):
    def __iter__(self) -> te.Self:
        return self

    def __next__(self) -> bytes:
        if not self.chunks:
            raise StopIteration

        return self.chunks.pop(0)


class AsyncBody(Body):
    def __aiter__(self) -> te.Self:
        return self

    async def __anext__(self) -> bytes:
        if not self.chunks:
            raise StopAsyncIteration

        return self.chunks.pop(0)

    async def aclose(self) -> None:
        await asyncio.sleep(0)
        self.close()


class BrokenBody(SyncBody):
    @te.override
    def close(self) -> None:
        raise OSError('broken')


class Resource(Body):
    """Iterable that is not its own iterator, as the response of an HTTP client."""

    def __iter__(self) -> t.Iterator[bytes]:
        yield b'one'


def _create_server(is_async: bool, **options: t.Any) -> t.Any:
    return AsyncXrpcServer(**options) if is_async else XrpcServer(**options)


@pytest.fixture(params=['sync', 'async', 'sync-in-thread'])
def kind(request: pytest.FixtureRequest) -> str:
    return t.cast('str', request.param)


@pytest.fixture
def body(kind: str) -> Body:
    return AsyncBody() if kind == 'async' else SyncBody()


def _serve(kind: str, body: Body, result: t.Any = None, **options: t.Any) -> t.Any:
    """Create a server whose method returns the body."""
    server = _create_server(kind != 'sync', **options)
    result = body if result is None else result

    async def download(_: object, ctx: Context[t.Any]) -> t.Any:
        return result

    server.add(lexicons.DOWNLOAD, download if kind == 'async' else returning(result))
    return server


def _add_middleware(server: t.Any, change: t.Callable[[XrpcResponse], XrpcResponse]) -> None:
    def middleware(ctx: Context[t.Any], call_next: t.Any) -> XrpcResponse:
        return change(call_next(ctx))

    async def async_middleware(ctx: Context[t.Any], call_next: t.Any) -> XrpcResponse:
        return change(await call_next(ctx))

    server.middleware(async_middleware if server.is_async else middleware)


def _download(server: AnyServer, method: str = 'GET') -> XrpcResponse:
    return call(server, _DOWNLOAD, _QUERY, method=method)


def _exchange(server: t.Any, body: Body, count: t.Optional[int] = None, method: str = 'GET') -> t.List[bytes]:
    """Call the method and read the response as an adapter does.

    Args:
        server: Server to call.
        body: Body that has to stay open until the response is read.
        count: Number of parts after which the client leaves.
        method: HTTP method.
    """
    parts: t.List[bytes] = []

    async def exchange_async() -> None:
        response = await server.handle(make_request(_DOWNLOAD, _QUERY, method=method, is_async=True))
        assert body.closed == 0
        stream = response.aiter_body()
        try:
            while count is None or len(parts) < count:
                parts.append(await stream.__anext__())
        except StopAsyncIteration:
            pass
        finally:
            await stream.close()

    if server.is_async:
        asyncio.run(exchange_async())
        return parts

    stream = server.handle(make_request(_DOWNLOAD, _QUERY, method=method)).iter_body()
    assert body.closed == 0
    try:
        while count is None or len(parts) < count:
            parts.append(next(stream))
    except StopIteration:
        pass
    finally:
        stream.close()
    return parts


def test_late_handler_of_a_sync_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_server._pipeline.is_late', returning(True))
    body = SyncBody()
    server = _serve('sync', body, Reply(body), limits=Limits(handler_timeout=_TIMEOUT))

    assert _download(server).status == 504
    assert body.closed == 1


@pytest.mark.parametrize('body', [SyncBody(), AsyncBody()], ids=['sync', 'async'])
@pytest.mark.asyncio
async def test_late_thread_of_an_async_server(body: Body) -> None:
    has_started, can_finish = threading.Event(), threading.Event()

    def download(_: object, ctx: Context[t.Any]) -> t.Any:
        has_started.set()
        can_finish.wait(_TIMEOUT)
        return Reply(body)

    server = _create_server(True, limits=Limits(handler_timeout=_TIMEOUT))
    server.add(lexicons.DOWNLOAD, download)

    exchange = asyncio.ensure_future(server.handle(make_request(_DOWNLOAD, _QUERY, is_async=True)))
    assert await asyncio.to_thread(has_started.wait, _TIMEOUT)
    skip_time(_TIMEOUT)
    response = await exchange
    assert (response.status, body.closed) == (504, 0)

    can_finish.set()
    assert await asyncio.to_thread(body.is_closed.wait, _TIMEOUT)
    assert body.closed == 1


def test_late_thread_after_the_event_loop() -> None:
    async def create() -> t.Callable[..., t.Any]:
        bodies = ProducedBodies(_create_server(True))
        respond = bodies.keep_result(returning(SyncBody()), is_async=False)
        assert bodies.finish() == []
        return respond

    respond = asyncio.run(create())
    respond()
    gc.collect()


@pytest.mark.asyncio
async def test_client_that_leaves_while_a_thread_works() -> None:
    body = SyncBody()
    has_started, can_finish = threading.Event(), threading.Event()

    def respond(_: XrpcRequest) -> XrpcResponse:
        has_started.set()
        can_finish.wait(_TIMEOUT)
        return XrpcResponse(body=body)

    server = _create_server(True)
    server.http_routes[_PATH] = respond
    exchange = asyncio.ensure_future(server.handle_http_route(_PATH, make_request('', is_async=True)))
    assert await asyncio.to_thread(has_started.wait, _TIMEOUT)
    exchange.cancel()
    await asyncio.gather(exchange, return_exceptions=True)

    can_finish.set()
    assert await asyncio.to_thread(body.is_closed.wait, _TIMEOUT)


@pytest.mark.asyncio
async def test_client_that_leaves_before_the_first_part() -> None:
    is_waiting = asyncio.Event()

    class Slow(AsyncBody):
        @te.override
        async def __anext__(self) -> bytes:
            is_waiting.set()
            await asyncio.sleep(_TIMEOUT)
            return b''

    body = Slow()
    exchange = asyncio.ensure_future(_serve('async', body).handle(make_request(_DOWNLOAD, _QUERY, is_async=True)))
    await is_waiting.wait()
    exchange.cancel()
    with pytest.raises(asyncio.CancelledError):
        await exchange

    assert body.closed == 1


@pytest.mark.asyncio
async def test_bodies_are_closed_even_if_the_client_leaves_again() -> None:
    can_close = asyncio.Event()
    is_closing = asyncio.Event()

    class Slow(AsyncBody):
        @te.override
        async def aclose(self) -> None:
            is_closing.set()
            await can_close.wait()
            self.close()

    body = Slow()
    server = _serve('async', body)
    _add_middleware(server, failing(RuntimeError()))
    exchange = asyncio.ensure_future(server.handle(make_request(_DOWNLOAD, _QUERY, is_async=True)))
    await is_closing.wait()
    exchange.cancel()
    await asyncio.gather(exchange, return_exceptions=True)
    assert body.closed == 0

    can_close.set()
    while not body.closed:  # noqa: ASYNC110
        await asyncio.sleep(0.001)


def test_first_part_that_fails(kind: str, body: Body) -> None:
    body.chunks = [t.cast('t.Any', 'text')]

    assert _download(_serve(kind, body)).status == 500
    assert body.closed == 1


def test_output_that_does_not_match_the_lexicon(kind: str, body: Body) -> None:
    server = _create_server(kind != 'sync', validate_output='raise')
    server.add(_IMAGE, returning(Reply(body, encoding='text/plain')))

    assert call(server, 'com.example.image').status == 500
    assert body.closed == 1


def test_headers_that_cannot_be_sent(kind: str, body: Body) -> None:
    server = _serve(kind, body, Reply(body, headers={'x-name': 'a\nb'}))

    assert _download(server).status == 500
    assert body.closed == 1


def test_stream_in_place_of_json(kind: str, body: Body) -> None:
    server = _create_server(kind != 'sync')
    server.add(lexicons.WAIT, returning(body))

    assert call(server, _WAIT).status == 500
    assert body.closed == 1


def test_middleware_that_fails(kind: str, body: Body) -> None:
    server = _serve(kind, body)
    _add_middleware(server, failing(RuntimeError()))

    assert _download(server).status == 500
    assert body.closed == 1


def test_middleware_that_replaces_the_response(kind: str, body: Body) -> None:
    server = _serve(kind, body)
    _add_middleware(server, lambda _: XrpcResponse(body=b'other'))

    assert _download(server).body == b'other'
    assert body.closed == 1


@BOTH
@pytest.mark.parametrize('fails', [False, True])
@pytest.mark.parametrize('layers', [1, 2])
def test_body_of_middleware_that_outer_middleware_drops(is_async: bool, fails: bool, layers: int) -> None:
    server = _create_server(is_async)
    server.add(lexicons.DOWNLOAD, returning(b''))
    bodies: t.List[Body] = [AsyncBody() if is_async else SyncBody() for _ in range(layers)]

    _add_middleware(server, failing(RuntimeError()) if fails else lambda _: XrpcResponse(body=b'other'))
    for body in bodies:
        _add_middleware(server, functools.partial(_replace_with, t.cast('t.Any', body)))

    assert _download(server).status == (500 if fails else 200)
    assert [body.closed for body in bodies] == [1] * layers


def _replace_with(body: t.Any, _: XrpcResponse) -> XrpcResponse:
    return XrpcResponse(body=body)


@BOTH
def test_inner_middleware_that_returns_something_else(is_async: bool) -> None:
    errors: t.List[Exception] = []

    def keep_error(error: Exception, _: object) -> None:
        errors.append(error)

    server = _create_server(is_async, on_error=keep_error)
    server.add(lexicons.DOWNLOAD, returning(b''))
    _add_middleware(server, lambda _: XrpcResponse(body=b'other'))
    _add_middleware(server, lambda _: t.cast('t.Any', {}))

    assert _download(server).status == 500
    assert 'Middleware must return XrpcResponse' in str(errors[0])


def test_middleware_that_calls_the_method_twice() -> None:
    bodies = [SyncBody(), SyncBody()]
    unused = list(bodies)

    def download(_: object, ctx: Context[t.Any]) -> t.Any:
        return unused.pop(0)

    def repeat(ctx: Context[t.Any], call_next: t.Any) -> t.Any:
        call_next(ctx)
        return call_next(ctx)

    server = _create_server(False)
    server.middleware(repeat)
    server.add(lexicons.DOWNLOAD, download)
    assert _exchange(server, bodies[1]) == [b'one', b'two']
    assert [body.closed for body in bodies] == [1, 1]


@pytest.mark.parametrize('is_threaded', [False, True])
def test_middleware_that_calls_the_method_twice_at_once(is_threaded: bool) -> None:
    bodies = [SyncBody(), SyncBody()]
    unused = list(bodies)
    both = threading.Barrier(2)

    def download(_: object, ctx: Context[t.Any]) -> t.Any:
        both.wait(_TIMEOUT)
        return unused.pop(0)

    async def download_async(_: object, ctx: Context[t.Any]) -> t.Any:
        await asyncio.sleep(0)
        return unused.pop(0)

    async def repeat(ctx: Context[t.Any], call_next: t.Any) -> t.Any:
        await asyncio.gather(call_next(ctx), call_next(ctx))
        return XrpcResponse(body=b'other')

    server = _create_server(True)
    server.middleware(repeat)
    server.add(lexicons.DOWNLOAD, download if is_threaded else download_async)
    assert _download(server).body == b'other'
    assert [body.closed for body in bodies] == [1, 1]


def test_stream_takes_the_place_of_its_body() -> None:
    first, second = SyncBody(), SyncBody()
    bodies = ProducedBodies(_create_server(False))
    bodies.keep(first)
    bodies.keep(second)
    stream = ResponseStream(first)
    bodies.replace(first, stream)

    # what was made last is closed first
    assert bodies.finish() == [stream, second]


def test_body_that_comes_back_is_closed_once() -> None:
    first, second = SyncBody(), SyncBody()
    bodies = ProducedBodies(_create_server(False))
    for body in (first, second, first):
        bodies.keep(XrpcResponse(body=body))

    assert bodies.finish() == [second, first]


@pytest.mark.parametrize('count', [None, 1])
def test_middleware_that_wraps_the_body(kind: str, body: Body, count: t.Optional[int]) -> None:
    async def shout_async(parts: t.AsyncIterable[bytes]) -> t.AsyncIterator[bytes]:
        async for part in parts:
            assert not body.closed
            yield part.upper()

    def shout(parts: t.Iterable[bytes]) -> t.Iterator[bytes]:
        for part in parts:
            assert not body.closed
            yield part.upper()

    def wrap(response: t.Any) -> XrpcResponse:
        return XrpcResponse(body=(shout if kind == 'sync' else shout_async)(response.body))

    server = _serve(kind, body)
    _add_middleware(server, wrap)
    assert _exchange(server, body, count) == [b'ONE', b'TWO'][:count]
    assert body.closed == 1


def test_head(kind: str, body: Body) -> None:
    assert _download(_serve(kind, body), method='HEAD').body == b''
    assert body.closed == 1


@pytest.mark.parametrize('count', [None, 0, 1])
def test_client_that_reads(kind: str, body: Body, count: t.Optional[int]) -> None:
    assert _exchange(_serve(kind, body), body, count) == [b'one', b'two'][:count]
    assert body.closed == 1


@BOTH
@pytest.mark.parametrize('method', ['GET', 'HEAD'])
def test_iterable_that_holds_a_connection(is_async: bool, method: str) -> None:
    resource = Resource()
    server = _create_server(is_async)
    server.add(lexicons.DOWNLOAD, returning(resource))

    if method == 'HEAD':
        _download(server, method)
    else:
        assert _exchange(server, resource) == [b'one']
    assert resource.closed == 1


@BOTH
@pytest.mark.parametrize(('method', 'headers'), [('HEAD', {}), ('GET', {'x-name': 'a\nb'})])
def test_http_route(is_async: bool, method: str, headers: t.Dict[str, str]) -> None:
    body = SyncBody()
    server = _create_server(is_async)
    server.http_routes[_PATH] = returning(XrpcResponse(headers=headers, body=body))
    request = make_request('', method=method, is_async=is_async)
    answer = server.handle_http_route(_PATH, request)

    response = asyncio.run(answer) if is_async else answer
    assert isinstance(response.body, bytes)
    assert body.closed == 1


@BOTH
def test_iteration_of_a_body_starts_once(is_async: bool) -> None:
    started: t.List[int] = []

    class Parts(Body):
        def __iter__(self) -> t.Iterator[bytes]:
            started.append(1)
            return iter([b'one'])

    body = Parts()
    server = _create_server(is_async)
    server.http_routes[_PATH] = returning(XrpcResponse(body=body))

    async def exchange_async() -> t.List[bytes]:
        response = await server.handle_http_route(_PATH, make_request('', is_async=True))
        stream = response.aiter_body()
        parts = [part async for part in stream]
        await stream.close()
        return parts

    if is_async:
        assert asyncio.run(exchange_async()) == [b'one']
    else:
        response = server.handle_http_route(_PATH, make_request(''))
        with contextlib.closing(response.iter_body()) as stream:
            assert list(stream) == [b'one']

    assert (len(started), body.closed) == (1, 1)


def _create_bad_body(name: str) -> t.Any:
    bodies: t.Dict[str, t.Any] = {'none': None, 'number': 5, 'text': 'text', 'mapping': {b'a': b'b'}, 'file': Body()}
    return bodies[name]


@BOTH
@pytest.mark.parametrize('name', ['none', 'number', 'text', 'mapping', 'file'])
@pytest.mark.parametrize('place', ['route', 'middleware'])
def test_body_that_cannot_be_sent(is_async: bool, name: str, place: str) -> None:
    body = _create_bad_body(name)
    errors: t.List[Exception] = []

    def on_error(error: Exception, _: object) -> None:
        errors.append(error)

    server = _create_server(is_async, on_error=on_error)
    if place == 'route':
        server.http_routes[_PATH] = returning(XrpcResponse(body=body))
        answer = server.handle_http_route(_PATH, make_request('', is_async=is_async))
        response = asyncio.run(answer) if is_async else answer
    else:
        server.add(lexicons.DOWNLOAD, returning(b''))
        _add_middleware(server, lambda _: XrpcResponse(body=body))
        response = _download(server)

    assert response.status == 500
    assert response.headers['content-type'] == 'application/json'
    assert [type(error) for error in errors] == [TypeError]
    assert 'Response body must be bytes' in str(errors[0])
    if isinstance(body, Body):
        assert body.closed == 1


def test_asynchronous_body_of_a_sync_server() -> None:
    server = XrpcServer()
    server.http_routes[_PATH] = returning(XrpcResponse(body=AsyncBody()))

    assert server.handle_http_route(_PATH, make_request('')).status == 500


@BOTH
@pytest.mark.parametrize('body_type', [bytearray, memoryview])
def test_body_in_another_buffer(is_async: bool, body_type: t.Callable[[bytes], t.Any]) -> None:
    server = _create_server(is_async)
    server.http_routes[_PATH] = returning(XrpcResponse(body=body_type(b'one')))
    answer = server.handle_http_route(_PATH, make_request('', is_async=is_async))
    response = asyncio.run(answer) if is_async else answer

    assert response.body == b'one'
    assert response.headers['content-length'] == '3'


@BOTH
def test_failure_to_close_is_logged(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    second = SyncBody()
    server = _create_server(is_async)
    server.add(lexicons.DOWNLOAD, returning(BrokenBody()))
    _add_middleware(server, lambda _: XrpcResponse(body=second))

    assert _exchange(server, second) == [b'one', b'two']
    assert second.closed == 1
    assert 'Failed to close a response body' in caplog.text


@pytest.mark.asyncio
async def test_stream_that_was_never_read() -> None:
    body: Body = SyncBody()
    ResponseStream(t.cast('t.Any', body)).close()
    assert body.closed == 1

    for body in (SyncBody(), AsyncBody()):
        stream = AsyncResponseStream(t.cast('t.Any', body))
        await stream.close()
        await stream.close()
        assert body.closed == 1


@BOTH
@pytest.mark.parametrize('is_refused', [False, True])
def test_messages_of_a_refused_subscription(is_async: bool, is_refused: bool) -> None:
    messages = SyncBody([])
    server = _create_server(is_async)
    server.add(lexicons.SUBSCRIBE, returning(messages))
    if is_refused:
        _add_middleware(server, failing(RuntimeError()))

    request = make_request('com.example.subscribe', _QUERY, is_async=is_async)
    opened = asyncio.run(server.run_in_loop(open_subscription_flow(server, request)))
    assert isinstance(opened, Subscribing) is not is_refused
    assert messages.closed == int(is_refused)
