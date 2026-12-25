import asyncio
import inspect
import logging
import threading
import typing as t

import pytest
from atproto_client.exceptions import NetworkError
from atproto_server import (
    AsyncCallNext,
    AsyncXrpcRouter,
    AsyncXrpcServer,
    CallNext,
    Context,
    Limits,
    Reply,
    XrpcResponse,
    XrpcRouter,
    XrpcServer,
)
from atproto_server._threads import iterate_in_thread
from atproto_server.auth import BearerAuth
from atproto_server.exceptions import ForbiddenError, NotFoundError, UpstreamError, XrpcServerError
from atproto_server.ext import run
from atproto_server.http import close_body_async
from atproto_server.middleware import Cache, RateLimit, Window
from atproto_server.middleware._base import CallMiddleware

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, call, failing, make_request, read_json, returning

SERVERS: t.Final = [XrpcServer, AsyncXrpcServer]


def _public_api(cls: type) -> t.Dict[str, t.List[str]]:
    return {
        name: list(inspect.signature(member).parameters) if inspect.isfunction(member) else [type(member).__name__]
        for name, member in ((name, inspect.getattr_static(cls, name)) for name in dir(cls))
        if not name.startswith('_')
    }


@pytest.mark.parametrize(('sync_cls', 'async_cls'), [(XrpcRouter, AsyncXrpcRouter), (XrpcServer, AsyncXrpcServer)])
def test_sync_and_async_classes_have_the_same_api(sync_cls: type, async_cls: type) -> None:
    sync_api, async_api = _public_api(sync_cls), _public_api(async_cls)
    sync_api.pop('wsgi', None)
    async_api.pop('asgi', None)

    assert sync_api == async_api
    assert list(inspect.signature(sync_cls).parameters) == list(inspect.signature(async_cls).parameters)


def test_plain_handler_of_an_async_server_runs_in_a_thread() -> None:
    server = AsyncXrpcServer()

    @server.query(lexicons.PING)
    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message=str(threading.current_thread() is threading.main_thread()))

    assert read_json(call(server, 'com.example.ping')) == {'message': 'False'}


@pytest.mark.parametrize('server_type', SERVERS)
@pytest.mark.parametrize(
    ('mode', 'status', 'is_logged'), [('raise', 500, True), ('log', 200, True), ('off', 200, False)]
)
def test_validation_of_output(
    server_type: t.Any, mode: t.Any, status: int, is_logged: bool, caplog: pytest.LogCaptureFixture
) -> None:
    server = server_type(validate_output=mode)
    server.add(lexicons.PING, returning({'message': 'a', 'actor': 'secret value'}))

    response = call(server, 'com.example.ping')

    assert response.status == status
    assert ('actor' in caplog.text) is is_logged
    assert 'secret value' not in caplog.text


@pytest.mark.parametrize('result', [None, 'text', b'bytes', 1, [], iter(())])
def test_wrong_result_is_an_internal_error(result: object) -> None:
    server = XrpcServer()
    server.add(lexicons.PING, returning(result))

    assert call(server, 'com.example.ping').status == 500


def test_result_of_a_method_without_output() -> None:
    server = XrpcServer()
    server.add(lexicons.TOUCH, returning(Reply(None, headers={'x-a': 'b'})))
    response = call(server, 'com.example.touch', method='POST')

    assert (response.status, response.body, response.headers['x-a']) == (200, b'', 'b')


@pytest.mark.parametrize('server_type', SERVERS)
def test_exception_handler_uses_the_closest_type(server_type: t.Any) -> None:
    server: AnyServer = server_type()
    server.exception_handler(LookupError)(lambda _: NotFoundError('Lookup'))
    server.exception_handler(KeyError)(lambda _: ForbiddenError('Key'))
    errors = iter([IndexError(), KeyError()])

    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        raise next(errors)

    server.add(lexicons.PING, ping)

    assert call(server, 'com.example.ping').status == 404
    assert call(server, 'com.example.ping').status == 403


@pytest.mark.parametrize('server_type', SERVERS)
def test_exception_handler_must_return_an_error(server_type: t.Any, caplog: pytest.LogCaptureFixture) -> None:
    server = server_type()
    server.exception_handler(LookupError)(returning(None))
    server.add(lexicons.PING, failing(LookupError()))
    server.http_routes['/route'] = failing(LookupError())

    assert call(server, 'com.example.ping').status == 500
    assert 'must return XrpcServerError' in caplog.text

    answer = server.handle_http_route('/route', make_request('', is_async=server.is_async))
    assert (asyncio.run(answer) if server.is_async else answer).status == 500


@pytest.mark.parametrize('headers', [{'retry-after': 5}, {'x-a': None}, {5: 'a'}])
def test_header_that_is_not_text_is_an_internal_error(headers: t.Any) -> None:
    server = XrpcServer()
    server.add(lexicons.PING, failing(ForbiddenError(headers=headers)))

    @server.procedure(lexicons.TOUCH)
    def touch(ctx: Context[None]) -> Reply[None]:
        return Reply(None, headers=headers)

    assert call(server, 'com.example.ping').status == 500
    assert call(server, 'com.example.touch', method='POST').status == 500


def test_context_replaces_headers_that_cannot_repeat() -> None:
    server = XrpcServer()

    def download(params: lexicons.KindParams, ctx: Context[None]) -> Reply[bytes]:
        ctx.response_headers['content-type'] = 'image/png'
        ctx.response_headers['set-cookie'] = 'b'
        return Reply(b'a', headers={'set-cookie': 'a'})

    server.add(lexicons.DOWNLOAD, download)
    headers = call(server, 'com.example.download', 'kind=a').headers

    assert headers.get_all('content-type') == ['image/png']
    assert headers.get_all('set-cookie') == ['a', 'b']


class _ClosableBody:
    """Body that nothing but an explicit call closes."""

    def __init__(self) -> None:
        self.is_closed = False

    def __iter__(self) -> t.Iterator[bytes]:
        return self

    def __next__(self) -> bytes:
        return b'part'

    def close(self) -> None:
        self.is_closed = True


@pytest.mark.parametrize('server_type', SERVERS)
def test_head_closes_the_body(server_type: t.Any) -> None:
    body = _ClosableBody()
    server = server_type()
    server.add(lexicons.DOWNLOAD, returning(body))

    assert call(server, 'com.example.download', 'kind=a', method='HEAD').body == b''
    assert body.is_closed


@pytest.mark.parametrize('server_type', SERVERS)
@pytest.mark.parametrize('is_failing', [True, False])
def test_middleware_that_loses_the_response_closes_its_body(server_type: t.Any, is_failing: bool) -> None:
    body = _ClosableBody()
    server = server_type()

    def finish() -> None:
        if is_failing:
            raise RuntimeError

    def lose(ctx: Context[object], call_next: t.Any) -> t.Any:
        call_next(ctx)
        finish()

    async def lose_async(ctx: Context[object], call_next: t.Any) -> t.Any:
        await call_next(ctx)
        finish()

    server.middleware(lose_async if server.is_async else lose)
    server.add(lexicons.DOWNLOAD, returning(body))

    assert call(server, 'com.example.download', 'kind=a').status == 500
    assert body.is_closed


def test_failure_of_an_exception_handler_is_an_internal_error() -> None:
    server = XrpcServer()
    server.exception_handler(LookupError)(failing(RuntimeError()))

    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        raise LookupError

    server.add(lexicons.PING, ping)

    assert call(server, 'com.example.ping').status == 500


@pytest.mark.parametrize('server_type', SERVERS)
def test_failure_of_on_error_does_not_replace_the_response(
    server_type: t.Any, caplog: pytest.LogCaptureFixture
) -> None:
    server = server_type(on_error=failing(RuntimeError()))
    server.add(lexicons.PING, returning(None))

    assert call(server, 'com.example.ping').status == 500
    assert 'on_error failed' in caplog.text


@pytest.mark.parametrize('server_type', SERVERS)
def test_middleware_sees_and_replaces_failures(server_type: t.Any) -> None:
    server = server_type()
    seen: t.List[XrpcServerError] = []

    def handle(ctx: Context[object], call_next: t.Any) -> XrpcResponse:
        try:
            return t.cast('XrpcResponse', call_next(ctx))
        except XrpcServerError as e:
            seen.append(e)
            return XrpcResponse.from_json({'message': 'replaced'})

    async def handle_async(ctx: Context[object], call_next: t.Any) -> XrpcResponse:
        try:
            return t.cast('XrpcResponse', await call_next(ctx))
        except XrpcServerError as e:
            seen.append(e)
            return XrpcResponse.from_json({'message': 'replaced'})

    server.middleware(handle_async if server.is_async else handle)
    server.add(lexicons.PING, failing(ZeroDivisionError()))

    assert read_json(call(server, 'com.example.ping')) == {'message': 'replaced'}
    assert isinstance(seen[0].__cause__, ZeroDivisionError)


def test_undeclared_error_is_logged_in_debug(caplog: pytest.LogCaptureFixture) -> None:
    server = XrpcServer(debug=True)

    def fail(params: lexicons.KindParams, ctx: Context[None]) -> lexicons.PingResponse:
        raise ForbiddenError(error=params.kind)

    server.add(lexicons.FAIL, fail)
    call(server, 'com.example.fail', 'kind=NoteLocked')
    assert not caplog.records

    call(server, 'com.example.fail', 'kind=Surprise')
    assert 'Surprise' in caplog.text


@pytest.mark.parametrize('server_type', SERVERS)
def test_custom_health(server_type: t.Any) -> None:
    assert read_json(call(server_type(health=lambda: {'version': '1'}), '_health')) == {'version': '1'}
    assert call(server_type(health=failing(RuntimeError())), '_health').status == 500


def test_limits_of_a_method_replace_those_of_the_server() -> None:
    server = XrpcServer(limits=Limits(query_length=5))
    server.add(lexicons.FAIL, returning(lexicons.PingResponse(message='')), limits=Limits(query_length=20))

    assert call(server, 'com.example.fail', 'kind=long').status == 200


def test_lifespans_run_once_and_end_in_reverse_order() -> None:
    server = XrpcServer()
    events: t.List[str] = []

    @server.lifespan
    def first() -> t.Iterator[None]:
        events.append('start first')
        yield
        events.append('stop first')

    @server.lifespan
    def second() -> t.Iterator[None]:
        events.append('start second')
        yield
        events.append('stop second')

    server.startup()
    server.startup()
    server.shutdown()
    server.shutdown()

    assert events == ['start first', 'start second', 'stop second', 'stop first']


def test_failed_lifespan_stops_the_started_ones() -> None:
    server = AsyncXrpcServer()
    events: t.List[str] = []

    @server.lifespan
    async def first() -> t.AsyncIterator[None]:
        events.append('start')
        try:
            yield
        finally:
            events.append('stop')

    @server.lifespan
    async def second() -> t.AsyncIterator[None]:
        raise RuntimeError('No database')
        yield

    with pytest.raises(RuntimeError, match='No database'):
        asyncio.run(server.startup())

    assert events == ['start', 'stop']


def test_slow_body_times_out() -> None:
    server = AsyncXrpcServer(limits=Limits(body_timeout=0.05))
    server.add(lexicons.UPLOAD, returning(None))
    request = make_request('com.example.upload', method='POST', is_async=True)

    async def never() -> bytes:
        await asyncio.sleep(10)
        return b''

    request.read_chunk = never

    assert asyncio.run(server.handle(request)).status == 408


@pytest.mark.parametrize('server', [XrpcServer(), AsyncXrpcServer()])
def test_run_explains_what_to_install(server: AnyServer, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, '_find_module', returning(None))

    with pytest.raises(RuntimeError, match='pip install'):
        server.run()


def test_labelers() -> None:
    server = XrpcServer()
    seen: t.List[t.Any] = []

    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        seen.append(ctx.labelers)
        return lexicons.PingResponse(message='')

    server.add(lexicons.PING, ping)
    header = 'did:plc:a;redact, did:web:b.example, did:plc:a'

    call(server, 'com.example.ping')
    call(server, 'com.example.ping', headers={'atproto-accept-labelers': header})
    assert seen[0] is None
    assert [(labeler.did, labeler.redact) for labeler in seen[1]] == [('did:plc:a', True), ('did:web:b.example', False)]
    assert call(server, 'com.example.ping', headers={'atproto-accept-labelers': 'nobody'}).status == 400


def test_objects_do_not_show_secrets() -> None:
    request = make_request('com.example.ping', 'token=secret', headers={'authorization': 'Bearer secret'})
    ctx = Context(lexicons.PING.Main, request, 'secret')

    assert 'secret' not in f'{request!r} {request.headers!r} {ctx!r} {Reply(b"secret", headers={"a": "secret"})!r}'


def test_client_errors_are_not_logged_as_failures(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, 'atproto_server')
    call(XrpcServer(), 'com.example.unknown')

    assert not caplog.records


@pytest.mark.asyncio
@pytest.mark.parametrize('turns', range(1, 13))
async def test_handler_of_a_client_that_is_gone_is_cancelled(turns: int) -> None:
    async def wait(_: Context[t.Any]) -> t.Dict[str, str]:
        await asyncio.sleep(60)
        return {'message': 'late'}

    server = AsyncXrpcServer()
    server.add(lexicons.PING, wait)
    task = asyncio.ensure_future(server.handle(make_request('com.example.ping', is_async=True)))
    for _ in range(turns):
        await asyncio.sleep(0)

    task.cancel()
    await asyncio.wait({task}, timeout=5)
    assert task.cancelled()


def _stop(*_: object) -> t.NoReturn:
    raise StopIteration


@pytest.mark.parametrize('place', ['handler', 'route', 'health', 'auth', 'timed'])
def test_stop_iteration_in_a_thread_is_an_internal_error(place: str) -> None:
    seen: t.List[Exception] = []
    options: t.Dict[str, t.Any] = {'health': _stop} if place == 'health' else {}
    if place == 'timed':
        options['limits'] = Limits(handler_timeout=5)

    server = AsyncXrpcServer(on_error=_append_to(seen), **options)
    server.http_routes['/route'] = _stop
    if place == 'auth':
        server.add(lexicons.PING, returning(None), auth=BearerAuth(_stop))
    else:
        server.add(lexicons.PING, _stop)

    async def ask() -> XrpcResponse:
        nsid = '_health' if place == 'health' else 'com.example.ping'
        request = make_request(nsid, headers={'authorization': 'Bearer a'}, is_async=True)
        answer = server.handle_http_route('/route', request) if place == 'route' else server.handle(request)
        return await asyncio.wait_for(answer, 5)

    assert asyncio.run(ask()).status == 500
    assert [str(error) for error in seen] == ['Function raised StopIteration']


@pytest.mark.asyncio
async def test_stop_iteration_while_a_source_is_closed_does_not_hang() -> None:
    class Source:
        def __iter__(self) -> t.Iterator[bytes]:
            return self

        def __next__(self) -> bytes:
            return b'a'

        close = _stop

    with pytest.raises(RuntimeError, match='Function raised'):
        await asyncio.wait_for(close_body_async(Source()), 5)

    items: t.Any = iterate_in_thread(Source())
    assert await items.__anext__() == b'a'
    with pytest.raises(RuntimeError, match='Function raised'):
        await asyncio.wait_for(items.aclose(), 5)


def _append_to(errors: t.List[Exception]) -> t.Callable[[Exception, object], None]:
    def on_error(error: Exception, _: object) -> None:
        errors.append(error)

    return on_error


def _pass(ctx: Context[object], call_next: CallNext) -> XrpcResponse:
    return call_next(ctx)


async def _pass_async(ctx: Context[object], call_next: AsyncCallNext) -> XrpcResponse:
    return await call_next(ctx)


class _PassingMiddleware(CallMiddleware):
    def __init__(self, is_after_auth: bool) -> None:
        self.is_after_auth = is_after_auth

    def call_flow(self, ctx: Context[t.Any], call_next: t.Any) -> t.Any:
        return call_next(ctx)


@pytest.mark.parametrize(
    'middleware',
    [
        _PassingMiddleware(is_after_auth=False),
        _PassingMiddleware(is_after_auth=True),
        Cache(5),
        RateLimit(Window(100, 60), key='address'),
        RateLimit(Window(100, 60), key=returning('a')),
    ],
)
@pytest.mark.parametrize('error', [NetworkError(), KeyError('a'), ValueError('a'), UpstreamError('a')])
@pytest.mark.parametrize('server_type', [XrpcServer, AsyncXrpcServer])
def test_on_error_gets_the_original_exception_behind_middleware(
    server_type: t.Any, error: Exception, middleware: CallMiddleware
) -> None:
    seen: t.List[Exception] = []
    server = server_type(on_error=_append_to(seen))
    server.exception_handler(KeyError)(returning(UpstreamError()))
    server.middleware(middleware)
    server.middleware(_pass_async if server.is_async else _pass)
    server.add(lexicons.PING, failing(error))

    assert call(server, 'com.example.ping').status == (500 if isinstance(error, ValueError) else 502)
    assert seen == [error]


def test_on_error_gets_what_middleware_raises_instead() -> None:
    seen: t.List[Exception] = []
    replacement = UpstreamError('b')
    server = XrpcServer(on_error=_append_to(seen))

    @server.middleware
    def replace(ctx: Context[object], call_next: CallNext) -> XrpcResponse:
        try:
            return call_next(ctx)
        except XrpcServerError:
            raise replacement from None

    server.add(lexicons.PING, failing(ValueError('a')))

    assert call(server, 'com.example.ping').status == 502
    assert seen == [replacement]
