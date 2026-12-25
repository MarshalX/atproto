import io
import typing as t
from operator import attrgetter, methodcaller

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

flask = pytest.importorskip('flask')

from atproto_server.ext.flask import get_request, mount_xrpc, require_auth  # noqa: E402


def test_blueprint_with_a_prefix() -> None:
    blueprint = flask.Blueprint('api', __name__, url_prefix='/api')
    mount_xrpc(blueprint, create_server())
    app = flask.Flask(__name__)
    app.register_blueprint(blueprint)

    client = create_client(app)
    assert_served(client, '/api')
    assert client.get('/xrpc/com.example.ping').status_code == 404


def test_lifespans_start_once_with_the_first_request_to_any_route() -> None:
    events: t.List[str] = []
    app = flask.Flask(__name__)
    app.get('/started')(lambda: {'events': events})
    mount_xrpc(app, create_server(events))
    assert events == []

    client = create_client(app)
    assert client.get('/started').json() == {'events': ['started']}
    assert_served(client)
    assert events == ['started']


def test_response_without_a_body_has_no_content_type() -> None:
    app = flask.Flask(__name__)
    mount_xrpc(app, create_server())

    assert 'content-type' not in create_client(app).post('/xrpc/com.example.touch').headers


def test_flask_answers_options() -> None:
    app = flask.Flask(__name__)
    mount_xrpc(app, create_server())

    assert create_client(app).options('/xrpc/com.example.ping').status_code == 200


def test_subscriptions_are_not_ignored() -> None:
    server = create_server()
    add_subscription(server)

    with pytest.raises(RuntimeError, match='WebSocket'):
        mount_xrpc(flask.Flask(__name__), server)

    app = flask.Flask(__name__)
    mount_xrpc(app, server, subscriptions='skip')
    assert_served(create_client(app))


def test_request_of_the_framework() -> None:
    server = XrpcServer()

    @server.query(lexicons.PING)
    def ping(ctx: Context[None]) -> lexicons.PingResponse:
        assert type(get_request(ctx)) is flask.Request
        return lexicons.PingResponse(message=get_request(ctx).args['name'])

    app = flask.Flask(__name__)
    mount_xrpc(app, server)

    assert create_client(app).get('/xrpc/com.example.ping?name=a').json() == {'message': 'a'}


def test_guarded_view_with_arguments_and_a_body() -> None:
    app = flask.Flask(__name__)

    @require_auth(TokenAuth())
    def save(user: str, number: int) -> t.Dict[str, t.Any]:
        return {'user': user, 'number': number, 'text': flask.request.get_json()}

    app.add_url_rule('/notes/<int:number>', view_func=t.cast('t.Any', save), methods=['POST'])
    client = create_client(app)
    assert client.post('/notes/1', json='a').status_code == 401
    assert client.post('/notes/1', json='a', headers=CREDENTIALS).json() == {'user': DID, 'number': 1, 'text': 'a'}


def test_guarded_asynchronous_view() -> None:
    app = flask.Flask(__name__)

    @require_auth(TokenAuth())
    async def me(user: str) -> str:
        return user

    app.add_url_rule('/me', view_func=t.cast('t.Any', me))
    client = create_client(app)
    assert client.get('/me').status_code == 401
    assert client.get('/me', headers=CREDENTIALS).text == DID


def _create_upload_server() -> XrpcServer:
    server = XrpcServer()

    @server.procedure(lexicons.UPLOAD)
    def upload(data: bytes, ctx: Context[None]) -> lexicons.UploadResponse:
        return lexicons.UploadResponse(size=len(data), sha256='')

    return server


@pytest.mark.parametrize(
    ('read', 'content_type', 'expected'),
    [
        (methodcaller('get_data', cache=False), 'image/png', 500),
        (attrgetter('form'), 'application/x-www-form-urlencoded', 500),
        (attrgetter('form'), 'image/png', 200),
        (attrgetter('stream'), 'image/png', 200),
        (methodcaller('get_data'), 'image/png', 200),
        (methodcaller('get_json', silent=True), 'application/json', 200),
    ],
)
def test_body_that_a_hook_has_touched(read: t.Callable[[t.Any], object], content_type: str, expected: int) -> None:
    app = flask.Flask(__name__)

    def touch_body() -> None:
        read(flask.request)

    app.before_request(touch_body)
    mount_xrpc(app, _create_upload_server())

    headers = {'content-type': content_type}
    response = create_client(app).post('/xrpc/com.example.upload', content=b'a=1', headers=headers)
    assert response.status_code == expected
    assert expected == 500 or response.json()['size'] == 3


def _read_a_part() -> None:
    flask.request.stream.read(1)


def _read_a_part_and_keep_the_rest() -> None:
    flask.request.stream.read(1)
    flask.request.get_data()


@pytest.mark.parametrize('is_blueprint', [False, True])
@pytest.mark.parametrize('is_chunked', [False, True])
@pytest.mark.parametrize('read', [_read_a_part, _read_a_part_and_keep_the_rest])
def test_body_without_the_part_that_a_hook_has_read(
    read: t.Callable[[], None], is_chunked: bool, is_blueprint: bool
) -> None:
    app = flask.Flask(__name__)
    app.before_request(read)
    if is_blueprint:
        blueprint = flask.Blueprint('api', __name__)
        mount_xrpc(blueprint, _create_upload_server())
        app.register_blueprint(blueprint)
    else:
        mount_xrpc(app, _create_upload_server())

    with serve_wsgi(app) as url:
        content = iter([b'abc']) if is_chunked else b'abc'
        assert httpx.post(f'{url}/xrpc/com.example.upload', content=content).status_code == 500


@pytest.mark.parametrize('name', ['get_data', 'form'])
@pytest.mark.parametrize(
    ('body', 'headers', 'expected'),
    [
        (b'0\r\n\r\n', {'Transfer-Encoding': 'chunked'}, b'200'),
        (b'abc', {'Content-Length': '10'}, b'400'),
    ],
)
def test_empty_or_cut_body_that_a_hook_has_read(
    name: str, body: bytes, headers: t.Dict[str, str], expected: bytes
) -> None:
    app = flask.Flask(__name__)

    def read() -> None:
        value = getattr(flask.request, name)
        if callable(value):
            value()

    app.before_request(read)
    mount_xrpc(app, _create_upload_server())
    with serve_wsgi(app) as url:
        assert post_raw(url, '/xrpc/com.example.upload', body, headers) == expected


def test_head_of_a_stream_has_no_length() -> None:
    server = XrpcServer()

    @server.query(lexicons.DOWNLOAD)
    def download(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[bytes]:
        yield b'part'

    app = flask.Flask(__name__)
    mount_xrpc(app, server)
    client = create_client(app)

    assert 'content-length' not in client.head('/xrpc/com.example.download?kind=a').headers


def _keep_body() -> None:
    flask.request.get_data()


@pytest.mark.parametrize('is_read', [False, True])
def test_chunked_body_without_a_marked_end_is_refused(is_read: bool) -> None:
    app = flask.Flask(__name__)
    if is_read:
        app.before_request(_keep_body)

    mount_xrpc(app, _create_upload_server())
    environ: t.Dict[str, t.Any] = {
        'REQUEST_METHOD': 'POST',
        'PATH_INFO': '/xrpc/com.example.upload',
        'CONTENT_TYPE': 'image/png',
        'HTTP_TRANSFER_ENCODING': 'chunked',
        'wsgi.input': io.BytesIO(b'3\r\nabc\r\n0\r\n\r\n'),
    }

    assert get_wsgi_status(app, environ) == '411'
