import asyncio
import importlib
import logging
import sys
import typing as t

import pytest
from atproto_server import AsyncXrpcServer, Context, XrpcResponse
from atproto_server.exceptions import ForbiddenError
from atproto_server.middleware import (
    CORS,
    AccessLog,
    CallRecord,
    Metrics,
    RequestId,
    Tracing,
    opentelemetry_tracing,
    prometheus_metrics,
)
from atproto_server.proxy import AsyncServiceProxy, ProxyRule, ServiceProxy

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, failing, returning
from tests.test_atproto_server.middleware.helpers import (
    bearer,
    create_auth,
    create_request,
    create_server,
    send,
    serve,
)

PING: t.Final = 'com.example.ping'
PONG: t.Final = returning({'message': 'pong'})
WELL_KNOWN: t.Final = '/.well-known/did.json'


def _create(is_async: bool, *middleware: t.Any, **options: t.Any) -> AnyServer:
    server = create_server(is_async)
    for item in middleware:
        server.middleware(item)

    server.add(lexicons.PING, PONG, **options)
    server.add(lexicons.WAIT, failing(ForbiddenError()))
    server.add(lexicons.FAIL, failing(KeyError('secret')))
    server.http_routes[WELL_KNOWN] = returning(XrpcResponse.from_json({}))
    return server


def test_request_has_an_id(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    ids: t.List[t.Optional[str]] = []

    def ping(ctx: Context[t.Any]) -> t.Dict[str, str]:
        ids.append(ctx.request.id)
        return {'message': 'pong'}

    server = create_server(is_async)
    server.middleware(RequestId())
    server.add(lexicons.PING, ping)
    server.add(lexicons.FAIL, failing(KeyError()))

    responses = [send(server, PING, headers={'x-request-id': 'chosen'}) for _ in range(2)]
    assert [response.headers['x-request-id'] for response in responses] == ids
    assert len({*ids, 'chosen'}) == 3
    assert send(server, 'com.example.unknown').headers['x-request-id']

    failed = send(server, 'com.example.fail', 'kind=a')
    assert vars(caplog.records[-1])['request_id'] == failed.headers['x-request-id']


@pytest.mark.parametrize(('given', 'is_kept'), [('a-B_1.2', True), ('a b', False), ('a\nb', False), ('a' * 129, False)])
def test_id_of_a_proxy(is_async: bool, given: str, is_kept: bool) -> None:
    server = _create(is_async, RequestId(trust_header=True))
    assert (send(server, PING, headers={'x-request-id': given}).headers['x-request-id'] == given) is is_kept


def _read_log(caplog: pytest.LogCaptureFixture) -> t.List[logging.LogRecord]:
    return [record for record in caplog.records if record.name == 'atproto_server.access']


def test_access_log(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    server = _create(is_async, AccessLog(), RequestId(), auth=create_auth(is_async))
    response = send(server, PING, headers={**bearer('did:plc:alice'), 'user-agent': 'tests'})
    (record,) = _read_log(caplog)
    fields = vars(record)['xrpc']

    assert 0 <= fields.pop('duration_ms') < 5000
    assert fields == {
        'client': '192.0.2.1',
        'http_method': 'GET',
        'method': PING,
        'requested': None,
        'status': 200,
        'did': 'did:plc:alice',
        'request_id': response.headers['x-request-id'],
        'user_agent': 'tests',
    }
    assert f'method="{PING}" status="200"' in record.getMessage()


def test_log_names_the_method_that_is_not_served_here(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    proxy: t.Any = AsyncServiceProxy if is_async else ServiceProxy
    server = create_server(
        is_async,
        proxy=proxy(
            allow=[ProxyRule(service='did:web:api.example.com#app', url='https://api.example.com', methods=['*'])],
            auth=create_auth(is_async),
            signer=returning(None),
        ),
    )
    server.middleware(AccessLog())
    send(server, 'com.example.other', headers={'atproto-proxy': 'did:web:api.example.com#app'})
    send(server, 'com.example.unknown')

    fields = [vars(record)['xrpc'] for record in _read_log(caplog)]
    assert [(each['method'], each['requested']) for each in fields] == [
        ('_proxied', 'com.example.other'),
        ('_unknown', 'com.example.unknown'),
    ]


def test_secrets_are_not_logged(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    server = _create(is_async, AccessLog(), auth=create_auth(is_async))
    server.add(lexicons.SAVE, returning({'text': 'a'}))
    headers = {**bearer('SECRET-1'), 'cookie': 'SECRET-2', 'dpop': 'SECRET-3', 'content-type': 'application/json'}

    send(server, PING, 'token=SECRET-4', headers=headers)
    send(server, 'com.example.save', 'folder=SECRET-5', method='POST', body=b'{"text":"SECRET-6"}', headers=headers)
    assert [vars(record)['xrpc']['status'] for record in _read_log(caplog)] == [200, 200]
    assert not [record for record in caplog.records if 'SECRET' in record.getMessage() + repr(vars(record))]


@pytest.mark.parametrize('text', ['a\nINFO forged', 'a\r\nb', 'a" status="200', '\x1b[2J', '\x7f\x85\u2028', '\udc80'])
def test_log_cannot_be_forged(is_async: bool, caplog: pytest.LogCaptureFixture, text: str) -> None:
    caplog.set_level(logging.INFO)
    server = _create(is_async, AccessLog())
    request = create_request(server, text, headers={'user-agent': text * 1000}, method=text, client=text)
    serve(server, request)
    (record,) = _read_log(caplog)

    message = record.getMessage()
    assert message.isascii()
    assert message.isprintable()
    assert message.replace('\\"', '').count(' status="') == 1
    assert len(message) < 6000


def test_names_are_bounded(is_async: bool) -> None:
    calls: t.List[CallRecord] = []
    server = _create(is_async, Metrics(calls.append))
    for nsid in (PING, 'COM.example.ping', 'com.example.wait', 'com.example.made.up', 'x' * 500, '', '_health'):
        send(server, nsid)
    for path in (WELL_KNOWN, '/made-up'):
        serve(server, create_request(server, ''), path)

    assert [(call.method, call.status) for call in calls] == [
        (PING, 200),
        (PING, 200),
        ('com.example.wait', 403),
        ('_unknown', 501),
        ('_unknown', 400),
        ('_unknown', 400),
        ('_health', 200),
        (WELL_KNOWN, 200),
        ('_unknown', 404),
    ]
    assert all(0 <= call.duration < 5 for call in calls)


def test_failure_of_an_observer_is_not_sent(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    assert send(_create(is_async, Metrics(failing(KeyError()))), PING).status == 200
    assert 'Metrics failed' in caplog.text


class _BrokenSpan:
    def __init__(self, failure: str) -> None:
        self._failure = failure

    def _run(self, step: str) -> None:
        if step == self._failure:
            raise RuntimeError(step)

    def open(self, *_: object) -> '_BrokenSpan':
        self._run('open')
        return self

    def __enter__(self) -> t.Callable[[int], None]:
        self._run('enter')
        return lambda _: self._run('status')

    def __exit__(self, *_: object) -> None:
        self._run('exit')


@pytest.mark.parametrize('failure', ['open', 'enter', 'status', 'exit'])
def test_failure_of_a_span_is_not_sent(is_async: bool, failure: str, caplog: pytest.LogCaptureFixture) -> None:
    server = _create(is_async, CORS(), Tracing(_BrokenSpan(failure).open))
    responses = [send(server, nsid) for nsid in (PING, 'com.example.wait')]

    assert [response.status for response in responses] == [200, 403]
    assert all(response.headers['access-control-allow-origin'] == '*' for response in responses)
    assert [record.getMessage() for record in caplog.records] == ['Tracing failed'] * 2


@pytest.mark.usefixtures('clock')
@pytest.mark.asyncio
async def test_client_that_leaves_is_recorded() -> None:
    calls: t.List[CallRecord] = []
    server = AsyncXrpcServer()
    server.middleware(Metrics(calls.append))

    @server.query(lexicons.WAIT)
    async def wait(_: Context[None]) -> lexicons.PingResponse:
        await asyncio.sleep(60)
        return lexicons.PingResponse(message='late')

    task = asyncio.ensure_future(server.handle(create_request(server, 'com.example.wait')))
    await asyncio.sleep(0.05)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert [(call.method, call.status) for call in calls] == [('com.example.wait', 499)]


def test_order_is_the_order_of_registration(is_async: bool) -> None:
    events: t.List[str] = []

    def trace(name: str) -> Tracing:
        class Span:
            def __enter__(self) -> t.Callable[[int], None]:
                events.append(f'{name} opened')
                return lambda status: events.append(f'{name} {status}')

            def __exit__(self, *_: object) -> None:
                events.append(f'{name} closed')

        return Tracing(lambda *_: Span())

    send(_create(is_async, trace('outer'), trace('inner')), PING)
    assert events == ['outer opened', 'inner opened', 'inner 200', 'inner closed', 'outer 200', 'outer closed']


@pytest.mark.parametrize(
    ('create', 'module', 'package'),
    [
        (prometheus_metrics, 'prometheus_client', 'prometheus-client'),
        (opentelemetry_tracing, 'opentelemetry.trace', 'opentelemetry-api'),
    ],
)
def test_missing_package(
    create: t.Callable[[], object], module: str, package: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, module.partition('.')[0], None)
    monkeypatch.setitem(sys.modules, module, None)
    with pytest.raises(ModuleNotFoundError, match=f'pip install {package}'):
        create()


def test_prometheus(is_async: bool) -> None:
    prometheus = pytest.importorskip('prometheus_client')
    registry = prometheus.CollectorRegistry()
    server = _create(is_async, prometheus_metrics(registry))
    for nsid in (PING, PING, 'com.example.unknown', 'com.example.other'):
        send(server, nsid)

    def count(method: str, status: str) -> object:
        return registry.get_sample_value('xrpc_requests_total', {'method': method, 'status': status})

    assert (count(PING, '200'), count('_unknown', '501')) == (2, 2)
    assert registry.get_sample_value('xrpc_request_duration_seconds_count', {'method': PING}) == 2


def test_opentelemetry(is_async: bool) -> None:
    pytest.importorskip('opentelemetry.sdk')
    trace: t.Any = importlib.import_module('opentelemetry.trace')
    sdk: t.Any = importlib.import_module('opentelemetry.sdk.trace')
    export: t.Any = importlib.import_module('opentelemetry.sdk.trace.export')
    memory: t.Any = importlib.import_module('opentelemetry.sdk.trace.export.in_memory_span_exporter')

    exporter = memory.InMemorySpanExporter()
    provider = sdk.TracerProvider()
    provider.add_span_processor(export.SimpleSpanProcessor(exporter))

    def ping(_: Context[t.Any]) -> t.Dict[str, str]:
        with provider.get_tracer('tests').start_as_current_span('database'):
            return {'message': 'pong'}

    server = create_server(is_async)
    server.middleware(opentelemetry_tracing(provider))
    server.add(lexicons.PING, ping)
    server.add(lexicons.FAIL, failing(KeyError()))
    trace_id = '0af7651916cd43dd8448eb211c80319c'
    send(server, PING, headers={'traceparent': f'00-{trace_id}-b7ad6b7169203331-01'})
    send(server, 'com.example.fail', 'kind=a')

    database, ping_span, failed_span = exporter.get_finished_spans()
    assert database.parent.span_id == ping_span.context.span_id
    assert f'{ping_span.context.trace_id:x}' == trace_id.lstrip('0')
    assert ping_span.name == PING
    assert dict(ping_span.attributes)['http.response.status_code'] == 200
    assert failed_span.status.status_code is trace.StatusCode.ERROR
    assert not trace.get_current_span().get_span_context().is_valid
