import io
import typing as t

import httpx
import pytest
from atproto_server import Context, XrpcServer

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance.app import DID, TokenAuth
from tests.test_atproto_server.conformance.harness import serve_wsgi
from tests.test_atproto_server.ext.helpers import (
    CREDENTIALS,
    add_subscription,
    assert_served,
    create_client,
    create_server,
    get_wsgi_status,
    post_raw,
)

pytest.importorskip('pyramid')

from atproto_server.ext.pyramid import get_request, mount_xrpc, require_auth
from pyramid.config import Configurator
from pyramid.events import NewRequest
from pyramid.request import Request
from pyramid.response import Response


class _DenyEverything:
    def identity(self, request: Request) -> None:
        return None

    def authenticated_userid(self, request: Request) -> None:
        return None

    def permits(self, request: Request, context: object, permission: str) -> bool:
        return False

    def remember(self, request: Request, userid: str, **kw: object) -> t.List[t.Tuple[str, str]]:
        return []

    def forget(self, request: Request, **kw: object) -> t.List[t.Tuple[str, str]]:
        return []


def _add_ordinary_view(config: Configurator, view: t.Callable[..., t.Any], **options: t.Any) -> None:
    config.add_route('ordinary', '/ordinary/{name}')
    config.add_view(view, route_name='ordinary', **options)


def _create_upload_server() -> XrpcServer:
    server = XrpcServer()

    @server.procedure(lexicons.UPLOAD)
    def upload(data: bytes, ctx: Context[None]) -> lexicons.UploadResponse:
        return lexicons.UploadResponse(size=len(data), sha256='')

    return server


def _mount_server(config: Configurator) -> None:
    mount_xrpc(config, create_server())


def _show_text(_: Request) -> Response:
    return Response('text')


def test_included_with_a_prefix() -> None:
    config = Configurator()
    config.include(_mount_server, route_prefix='/api')

    client = create_client(config.make_wsgi_app())
    assert_served(client, '/api')
    assert client.get('/xrpc/com.example.ping').status_code == 404


def test_protection_of_the_application_stays_with_its_own_views() -> None:
    config = Configurator()
    config.set_security_policy(_DenyEverything())
    config.set_default_permission('view')
    _add_ordinary_view(config, _show_text)
    mount_xrpc(config, create_server())

    client = create_client(config.make_wsgi_app())
    assert_served(client)
    assert client.get('/ordinary/a').status_code == 403


def test_csrf_check_of_the_application_stays_with_its_own_views() -> None:
    config = Configurator()
    config.set_default_csrf_options(require_csrf=True)
    config.set_csrf_storage_policy(_create_csrf_policy())
    _add_ordinary_view(config, _show_text)
    mount_xrpc(config, create_server())

    client = create_client(config.make_wsgi_app())
    assert_served(client)
    assert client.post('/ordinary/a').status_code == 400


def _create_csrf_policy() -> t.Any:
    from pyramid.csrf import CookieCSRFStoragePolicy

    return CookieCSRFStoragePolicy()


def test_lifespans_start_once_with_the_first_request_to_any_route() -> None:
    events: t.List[str] = []
    config = Configurator()

    def show_events(_: Request) -> t.List[str]:
        return events

    _add_ordinary_view(config, show_events, renderer='json')
    mount_xrpc(config, create_server(events))

    client = create_client(config.make_wsgi_app())
    assert events == []
    assert client.get('/ordinary/a').json() == ['started']
    assert_served(client)
    assert events == ['started']


def test_response_without_a_body_has_no_content_type() -> None:
    config = Configurator()
    mount_xrpc(config, create_server())

    assert 'content-type' not in create_client(config.make_wsgi_app()).post('/xrpc/com.example.touch').headers


def test_subscriptions_are_not_ignored() -> None:
    server = create_server()
    add_subscription(server)

    with pytest.raises(RuntimeError, match='WebSocket'):
        mount_xrpc(Configurator(), server)

    config = Configurator()
    mount_xrpc(config, server, subscriptions='skip')
    assert_served(create_client(config.make_wsgi_app()))


def test_request_of_the_framework() -> None:
    server = XrpcServer()

    @server.query(lexicons.PING)
    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message=t.cast('t.Any', get_request(ctx)).GET['name'])

    config = Configurator()
    mount_xrpc(config, server)

    assert create_client(config.make_wsgi_app()).get('/xrpc/com.example.ping?name=a').json() == {'message': 'a'}


def test_guarded_view_with_a_renderer_and_a_body() -> None:
    @require_auth(TokenAuth())
    def save(request: t.Any, user: str) -> t.Dict[str, t.Any]:
        return {'user': user, 'name': request.matchdict['name'], 'text': request.json_body}

    config = Configurator()
    _add_ordinary_view(config, save, renderer='json')

    client = create_client(config.make_wsgi_app())
    refusal = client.post('/ordinary/a', json='a')
    assert (refusal.status_code, refusal.json()['error']) == (401, 'AuthenticationRequired')
    assert client.post('/ordinary/a', json='a', headers=CREDENTIALS).json() == {'user': DID, 'name': 'a', 'text': 'a'}


def _create_app_with_hook(read: t.Callable[[t.Any], None]) -> t.Any:
    def run_hook(event: t.Any) -> None:
        read(event.request)

    config = Configurator()
    config.add_subscriber(run_hook, NewRequest)
    mount_xrpc(config, _create_upload_server())
    return config.make_wsgi_app()


def _read_input(request: t.Any) -> None:
    request.body_file.read(1)


def _read_input_and_keep_the_rest(request: t.Any) -> None:
    request.environ['wsgi.input'].read(1)
    request.make_body_seekable()


def _keep_body(request: t.Any) -> None:
    request.make_body_seekable()
    request.body_file.read()


@pytest.mark.parametrize(
    ('read', 'is_chunked', 'expected'),
    [
        (_read_input, False, 500),
        (_read_input, True, 500),
        (_read_input_and_keep_the_rest, True, 500),
        (_keep_body, False, 200),
        (_keep_body, True, 200),
    ],
)
def test_body_that_a_hook_has_read(read: t.Callable[[t.Any], None], is_chunked: bool, expected: int) -> None:
    with serve_wsgi(_create_app_with_hook(read)) as url:
        content = iter([b'abc']) if is_chunked else b'abc'
        response = httpx.post(f'{url}/xrpc/com.example.upload', content=content, timeout=None)

    assert response.status_code == expected
    assert expected == 500 or response.json()['size'] == 3


def test_empty_chunked_body_that_a_hook_has_read() -> None:
    with serve_wsgi(_create_app_with_hook(_keep_body)) as url:
        headers = {'Transfer-Encoding': 'chunked'}
        assert post_raw(url, '/xrpc/com.example.upload', b'0\r\n\r\n', headers) == b'200'


def test_kept_body_of_a_subrequest_is_rewound() -> None:
    def call_method(request: t.Any) -> Response:
        create: t.Callable[..., t.Any] = t.cast('t.Any', Request).blank
        subrequest = create('/xrpc/com.example.upload', POST=b'abc', content_type='image/png')
        subrequest.body_file.read()
        return t.cast('Response', request.invoke_subrequest(subrequest))

    config = Configurator()
    _add_ordinary_view(config, call_method)
    mount_xrpc(config, _create_upload_server())

    assert create_client(config.make_wsgi_app()).get('/ordinary/a').json()['size'] == 3


def test_line_break_is_a_part_of_a_path() -> None:
    config = Configurator()
    mount_xrpc(config, create_server())

    client = create_client(config.make_wsgi_app())
    assert client.get('/xrpc/com.example.ping%0A').status_code == 400
    assert client.get('/.well-known/did.json%0A').status_code == 404


def _show_optional(request: t.Any, user: t.Optional[str] = None) -> Response:
    return Response(f'{request.matchdict["name"]} {user}')


def _show_extra(request: t.Any, user: str, extra: t.Optional[str] = None, **options: str) -> Response:
    return Response(f'{request.matchdict["name"]} {user}')


def _show_optional_with_context(context: object, request: t.Any, user: t.Optional[str] = None) -> Response:
    return Response(f'{request.matchdict["name"]} {user}')


@pytest.mark.parametrize('view', [_show_optional, _show_extra, _show_optional_with_context])
def test_guarded_view_with_default_arguments(view: t.Callable[..., Response]) -> None:
    config = Configurator()
    guard: t.Any = require_auth(TokenAuth())
    _add_ordinary_view(config, guard(view))

    client = create_client(config.make_wsgi_app())
    assert client.get('/ordinary/a', headers=CREDENTIALS).text == f'a {DID}'


def test_two_servers_under_different_prefixes() -> None:
    config = Configurator()
    for prefix in ('first', 'second'):
        with t.cast('t.Any', config).route_prefix_context(prefix):
            _mount_server(config)

    client = create_client(config.make_wsgi_app())
    assert_served(client, '/first')
    assert_served(client, '/second')


@pytest.mark.parametrize('is_read', [False, True])
def test_chunked_body_without_a_marked_end_is_refused(is_read: bool) -> None:
    app = _create_app_with_hook(_keep_body if is_read else lambda _: None)
    environ: t.Dict[str, t.Any] = {
        'REQUEST_METHOD': 'POST',
        'PATH_INFO': '/xrpc/com.example.upload',
        'CONTENT_TYPE': 'image/png',
        'HTTP_TRANSFER_ENCODING': 'chunked',
        'wsgi.input': io.BytesIO(b'3\r\nabc\r\n0\r\n\r\n'),
    }

    assert get_wsgi_status(app, environ) == '411'
