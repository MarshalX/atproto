import asyncio
import contextlib
import functools
import typing as t

import pytest
from atproto_server import AsyncXrpcServer, Context, XrpcResponse, XrpcServer
from atproto_server.exceptions import ForbiddenError

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance.app import DID, AsyncTokenAuth, TokenAuth
from tests.test_atproto_server.ext.django_project import MIDDLEWARE, use_urls
from tests.test_atproto_server.ext.helpers import CREDENTIALS, DID_DOCUMENT, add_subscription, create_server
from tests.test_atproto_server.helpers import returning

pytest.importorskip('django')

from asgiref.sync import sync_to_async
from atproto_server.ext.django import _LimitedBody, get_request, mount_xrpc, require_auth, wrap_asgi_application
from django.core.asgi import get_asgi_application
from django.db import connection, connections
from django.http import HttpRequest, HttpResponse
from django.test import AsyncClient, AsyncRequestFactory, Client
from django.urls import include, path
from django.utils.decorators import method_decorator
from django.views import View

AnyServer = t.Union[XrpcServer, AsyncXrpcServer]


@contextlib.contextmanager
def _run_project(
    server: AnyServer, *views: t.Any, client: t.Optional[Client] = None, **settings: t.Any
) -> t.Generator[Client, None, None]:
    def create_patterns() -> t.List[t.Any]:
        patterns = list(views)
        mount_xrpc(patterns, server)
        return patterns

    with use_urls(create_patterns, **settings):
        yield client or Client(headers=CREDENTIALS)


def _assert_served(client: Client, prefix: str = '') -> None:
    assert client.get(f'{prefix}/xrpc/com.example.ping').json() == {'message': 'pong'}
    assert client.get(f'{prefix}/xrpc/com.example.ping/').json() == {'message': 'pong'}
    assert client.get(f'{prefix}/xrpc/_health').json() == {'status': 'ok'}
    assert client.get(f'{prefix}/.well-known/did.json').json() == DID_DOCUMENT
    assert client.generic('POST', f'{prefix}/xrpc/com.example.touch').status_code == 200


def _show_text(_: HttpRequest) -> HttpResponse:
    return HttpResponse('text')


@pytest.mark.parametrize('append_slash', [True, False])
def test_append_slash_changes_nothing(append_slash: bool) -> None:
    with _run_project(create_server(), path('page/', _show_text), APPEND_SLASH=append_slash) as client:
        _assert_served(client)
        assert client.get('/page').status_code == (301 if append_slash else 404)
        assert client.get('/.well-known/did.json/').status_code == 404


def test_included_with_a_prefix() -> None:
    patterns: t.List[t.Any] = []
    mount_xrpc(patterns, create_server())

    with use_urls(lambda: [path('api/', include(patterns))]):
        client = Client()
        _assert_served(client, '/api')
        assert client.get('/xrpc/com.example.ping').status_code == 404


def test_csrf_check_stays_with_other_views() -> None:
    with _run_project(create_server(), path('page/', _show_text), client=Client(enforce_csrf_checks=True)) as client:
        _assert_served(client)
        assert client.post('/page/').status_code == 403


def test_login_stays_required_for_other_views() -> None:
    pytest.importorskip('django', minversion='5.1')
    middleware = [*MIDDLEWARE, 'django.contrib.auth.middleware.LoginRequiredMiddleware']

    with _run_project(create_server(), path('page/', _show_text), MIDDLEWARE=middleware) as client:
        _assert_served(client)
        assert client.get('/page/').status_code == 302


def test_response_without_a_body_has_no_content_type() -> None:
    with _run_project(create_server()) as client:
        assert 'content-type' not in client.generic('POST', '/xrpc/com.example.touch').headers


def test_subscriptions_are_not_ignored() -> None:
    server = create_server()
    add_subscription(server)

    with pytest.raises(RuntimeError, match='WebSocket'):
        mount_xrpc([], server)

    mount_xrpc([], server, subscriptions='skip')


@pytest.fixture
def atomic_requests(monkeypatch: pytest.MonkeyPatch) -> t.Iterator[None]:
    with use_urls(list):
        monkeypatch.setitem(connections.settings['default'], 'ATOMIC_REQUESTS', True)
        with connection.cursor() as cursor:
            cursor.execute('CREATE TABLE note (text TEXT)')
        yield
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE note')


def _count_notes() -> int:
    with connection.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM note')
        return int(cursor.fetchone()[0])


@pytest.mark.usefixtures('atomic_requests')
def test_error_rolls_the_transaction_back() -> None:
    server = XrpcServer()

    @server.procedure(lexicons.SAVE)
    def save(params: lexicons.NoteParams, data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
        assert connection.in_atomic_block
        with connection.cursor() as cursor:
            cursor.execute('INSERT INTO note VALUES (%s)', [data.text])
        if params.folder == 'locked':
            raise ForbiddenError

        return lexicons.NoteResponse(text=data.text)

    with _run_project(server) as client:
        url = '/xrpc/com.example.save?folder='
        assert client.post(f'{url}locked', {'text': 'a'}, 'application/json').status_code == 403
        assert _count_notes() == 0
        assert client.post(f'{url}inbox', {'text': 'a'}, 'application/json').status_code == 200
        assert _count_notes() == 1


@pytest.mark.usefixtures('atomic_requests')
def test_asynchronous_server_works_with_atomic_requests() -> None:
    server = AsyncXrpcServer()
    server.add(lexicons.PING, returning(lexicons.PingResponse(message='pong')))

    async def get_status() -> int:
        response = await AsyncClient().get('/xrpc/com.example.ping')
        return response.status_code

    with _run_project(server):
        assert asyncio.run(get_status()) == 200


def _read_body_first(get_response: t.Callable[[HttpRequest], HttpResponse]) -> t.Callable[[HttpRequest], HttpResponse]:
    def middleware(request: HttpRequest) -> HttpResponse:
        assert request.body
        return get_response(request)

    return middleware


def test_middleware_may_read_the_body_before() -> None:
    server = XrpcServer()

    @server.procedure(lexicons.CREATE)
    def create(data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
        return lexicons.NoteResponse(text=data.text)

    with _run_project(server, MIDDLEWARE=[*MIDDLEWARE, f'{__name__}._read_body_first']) as client:
        response = client.post('/xrpc/com.example.create', {'text': 'a'}, 'application/json')

    assert response.json() == {'text': 'a'}


def test_request_of_the_framework() -> None:
    server = XrpcServer()

    @server.query(lexicons.PING)
    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        request = get_request(ctx)
        return lexicons.PingResponse(message=f'{request.GET["name"]} {request.user}')

    with _run_project(server) as client:
        assert client.get('/xrpc/com.example.ping?name=a').json() == {'message': 'a AnonymousUser'}


def test_synchronous_server_streams_under_asgi() -> None:
    server = XrpcServer()

    @server.query(lexicons.DOWNLOAD)
    def download(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[bytes]:
        for index in range(params.count):
            yield f'{index};'.encode()

    async def read() -> bytes:
        response: t.Any = await AsyncClient().get('/xrpc/com.example.download?kind=parts&count=3')
        assert response.is_async
        return b''.join([part async for part in response.streaming_content])

    with _run_project(server):
        assert asyncio.run(read()) == b'0;1;2;'


def test_guarded_view_with_arguments_and_a_body() -> None:
    @require_auth(TokenAuth())
    def save(request: HttpRequest, user: str, number: int) -> HttpResponse:
        return HttpResponse(f'{user} {number} {request.POST["text"]}')

    with _run_project(create_server(), path('notes/<int:number>', save)) as client:
        assert client.post('/notes/1', {'text': 'a'}).content.decode() == f'{DID} 1 a'
        assert Client().post('/notes/1', {'text': 'a'}).status_code == 401


def test_guarded_class_based_view() -> None:
    @method_decorator(require_auth(TokenAuth()), name='dispatch')
    class Me(View):
        def get(self, request: HttpRequest, user: str, number: int) -> HttpResponse:
            return HttpResponse(f'{user} {number}')

    with _run_project(create_server(), path('notes/<int:number>', Me.as_view())) as client:
        assert client.get('/notes/1').content.decode() == f'{DID} 1'
        assert Client().get('/notes/1').status_code == 401


def _keep(view: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    @functools.wraps(view)
    def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
        return view(*args, **kwargs)

    return wrapper


@pytest.mark.parametrize('auth', [TokenAuth(), AsyncTokenAuth()])
def test_guarded_asynchronous_class_based_view(auth: t.Any) -> None:
    guard: t.Any = require_auth(auth)

    @method_decorator(guard, name='dispatch')
    class Whole(View):
        async def get(self, request: HttpRequest, user: str) -> HttpResponse:
            return HttpResponse(user)

    @method_decorator([_keep, guard, _keep], name='dispatch')
    class Decorated(View):
        async def get(self, request: HttpRequest, user: str) -> HttpResponse:
            return HttpResponse(user)

    class Method(View):
        @method_decorator(guard)
        async def get(self, request: HttpRequest, user: str) -> HttpResponse:
            return HttpResponse(user)

    async def get(url: str, headers: t.Dict[str, str]) -> t.Tuple[int, str]:
        response: t.Any = await AsyncClient().get(url, headers=headers)
        return response.status_code, response.content.decode()

    # Django before 5 does not notice that a decorated method is asynchronous
    classes: t.List[t.Type[View]] = [Whole, Decorated, *([Method] if t.cast('t.Any', Method).view_is_async else [])]
    views = [path(view.__name__, t.cast('t.Any', view.as_view())) for view in classes]
    with _run_project(AsyncXrpcServer(), *views):
        for view in classes:
            assert asyncio.run(get(f'/{view.__name__}', CREDENTIALS)) == (200, DID)
            assert asyncio.run(get(f'/{view.__name__}', {}))[0] == 401


def test_bare_method_of_a_class_is_refused() -> None:
    class Me(View):
        def get(self, request: HttpRequest, user: str) -> HttpResponse:
            return HttpResponse(user)

    with pytest.raises(TypeError, match='method_decorator'):
        t.cast('t.Any', require_auth(TokenAuth()))(Me.get)


def test_websocket_starts_the_server_without_lifespans() -> None:
    events: t.List[str] = []
    server = AsyncXrpcServer()

    @server.lifespan
    async def lifespan() -> t.AsyncIterator[None]:
        events.append('started')
        yield

    async def connect() -> None:
        async def receive() -> t.Dict[str, t.Any]:
            return {'type': 'websocket.connect'}

        async def send(message: t.Any) -> None:
            events.append(message['type'])

        scope: t.Dict[str, t.Any] = {
            'type': 'websocket',
            'path': '/xrpc/com.example.subscribe',
            'headers': [],
            'query_string': b'',
        }
        await wrap_asgi_application(_never_call, server)(scope, receive, send)

    asyncio.run(connect())
    assert events == ['started', 'websocket.close']


def _parse_form_first(get_response: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    def middleware(request: HttpRequest) -> t.Any:
        assert request.POST['text'] == 'a'
        return get_response(request)

    return middleware


def test_body_that_middleware_has_parsed_is_not_taken_for_an_empty_one() -> None:
    server = XrpcServer()
    server.add(lexicons.UPLOAD, returning(lexicons.UploadResponse(size=0, sha256='')))

    with _run_project(server, MIDDLEWARE=[*MIDDLEWARE, f'{__name__}._parse_form_first']) as client:
        assert client.post('/xrpc/com.example.upload', {'text': 'a'}).status_code == 500


def test_asynchronous_auth_needs_an_asynchronous_view() -> None:
    with pytest.raises(TypeError, match='asynchronous view'):
        require_auth(t.cast('t.Any', AsyncTokenAuth()))(_show_text)


def test_wrapped_application_keeps_other_connections() -> None:
    paths = []

    async def inner(scope: t.Any, receive: t.Any, send: t.Any) -> None:
        paths.append(scope['path'])

    application = wrap_asgi_application(inner, AsyncXrpcServer(), prefix='/api/xrpc')

    async def connect() -> None:
        for kind in ('http', 'websocket'):
            await application({'type': kind, 'path': '/chat'}, _never_call, _never_call)

    asyncio.run(connect())
    assert paths == ['/chat', '/chat']


async def _never_call(*_: object) -> t.Any:
    raise AssertionError


def test_second_server_is_refused() -> None:
    patterns: t.List[t.Any] = [path('admin/', View.as_view())]
    mount_xrpc(patterns, XrpcServer())

    with pytest.raises(RuntimeError, match='already'):
        mount_xrpc(patterns, XrpcServer())


class _Source(t.AsyncIterator[bytes]):
    def __init__(self) -> None:
        self.is_closed = False

    async def __anext__(self) -> bytes:
        return b'part'

    async def aclose(self) -> None:
        self.is_closed = True


@pytest.mark.asyncio
async def test_response_that_is_dropped_before_its_first_part_is_closed() -> None:
    source = _Source()
    server = AsyncXrpcServer()
    server.http_routes['/route'] = lambda _: XrpcResponse(body=source)
    patterns: t.List[t.Any] = []
    mount_xrpc(patterns, server)
    with use_urls(lambda: patterns):
        response = await patterns[-1].callback(AsyncRequestFactory().get('/route'))
        assert not source.is_closed

        await sync_to_async(response.close)()

    assert source.is_closed


def _wait_after_the_view(get_response: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    async def middleware(request: HttpRequest) -> t.Any:
        response = await get_response(request)
        t.cast('t.Any', request).scope['entered'].set()
        await asyncio.sleep(60)
        return response

    return middleware


t.cast('t.Any', _wait_after_the_view).async_capable = True
t.cast('t.Any', _wait_after_the_view).sync_capable = False


@pytest.mark.asyncio
@pytest.mark.parametrize('is_cancelled', [False, True])
async def test_response_that_does_not_start_is_closed(is_cancelled: bool) -> None:
    source = _Source()
    server = AsyncXrpcServer()
    server.http_routes['/route'] = lambda _: XrpcResponse(body=source)
    patterns: t.List[t.Any] = []
    mount_xrpc(patterns, server)
    entered = asyncio.Event()
    messages = [{'type': 'http.request', 'body': b''}]

    async def receive() -> t.Any:
        if not messages:
            await asyncio.sleep(60)
        return messages.pop()

    async def send(_: object) -> None:
        raise ConnectionResetError

    scope = {
        'type': 'http',
        'method': 'GET',
        'path': '/route',
        'query_string': b'',
        'headers': [(b'host', b'localhost')],
        'entered': entered,
    }
    middleware = [f'{__name__}._wait_after_the_view'] if is_cancelled else []
    with use_urls(lambda: patterns, MIDDLEWARE=middleware):
        application = wrap_asgi_application(get_asgi_application(), server)
        exchange = asyncio.ensure_future(application(scope, receive, send))
        if is_cancelled:
            await asyncio.wait_for(entered.wait(), 10)
            exchange.cancel()

        failure = (await asyncio.gather(exchange, return_exceptions=True))[0]

    assert isinstance(failure, asyncio.CancelledError if is_cancelled else ConnectionResetError)

    assert source.is_closed


@pytest.mark.asyncio
async def test_body_repeated_by_middleware_does_not_hold_the_event_loop() -> None:
    calls: t.List[int] = []

    async def receive() -> t.Any:
        calls.append(1)
        return {'type': 'http.request', 'body': b'', 'more_body': False}

    body = _LimitedBody(receive, 10)
    await body.receive()
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(body.receive(), 0.05)

    assert len(calls) == 2


@pytest.mark.asyncio
async def test_rest_of_a_large_body_is_skipped() -> None:
    parts: t.List[t.Any] = [{'type': 'http.request', 'body': b'abc', 'more_body': number < 4} for number in range(5)]
    messages = [*parts, {'type': 'http.disconnect'}]

    async def receive() -> t.Any:
        return messages.pop(0)

    body = _LimitedBody(receive, 3)
    received = [await body.receive() for _ in range(3)]
    assert [message.get('more_body') for message in received] == [True, False, None]


@pytest.mark.asyncio
async def test_body_is_not_cut_at_its_exact_limit() -> None:
    messages = [{'type': 'http.request', 'body': body, 'more_body': True} for body in (b'x', b'abc')]

    async def receive() -> t.Any:
        return messages.pop()

    body = _LimitedBody(receive, 3)
    assert [(await body.receive())['more_body'] for _ in range(2)] == [True, False]
