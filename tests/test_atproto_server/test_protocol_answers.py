"""Answers that clients of XRPC services rely on: statuses, error names and frames."""

import asyncio
import json
import typing as t

import pytest
from atproto_server import AsyncXrpcServer, Context, XrpcResponse, XrpcServer
from atproto_server.auth import AsyncBearerAuth, BearerAuth
from atproto_server.exceptions import AuthRequiredError, InvalidRequestError
from atproto_server.subscriptions import Frame

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, call, make_request, read_json, returning

_JSON: t.Final = {'content-type': 'application/json'}
_MORE_THAN_THE_LIMIT: t.Final = 2_000_000


def _echo(params: lexicons.EchoParams, ctx: Context[None]) -> lexicons.EchoResponse:
    return lexicons.EchoResponse(**{name: getattr(params, name) for name in lexicons.EchoResponse.model_fields})


def _ping(ctx: Context[None]) -> lexicons.PingResponse:
    return lexicons.PingResponse(message='pong')


def _whoami(ctx: Context[str]) -> lexicons.PingResponse:
    return lexicons.PingResponse(message='known')


def _refuse_token(_: str) -> None: ...


async def _refuse_token_async(_: str) -> None: ...


def _fail(params: lexicons.KindParams, ctx: Context[None]) -> lexicons.PingResponse:
    if params.kind == 'declared':
        raise InvalidRequestError('Note is locked', error='NoteLocked')
    if params.kind == 'auth':
        raise AuthRequiredError('Log in')

    raise RuntimeError(params.kind)


def _save(params: lexicons.NoteParams, data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
    return lexicons.NoteResponse(folder=params.folder, text=data.text)


def _create(data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
    return lexicons.NoteResponse(text=data.text)


def _touch(ctx: Context[None]) -> None:
    return None


def _upload(data: bytes, ctx: Context[None]) -> lexicons.UploadResponse:
    return lexicons.UploadResponse(size=len(data), sha256='')


async def _subscribe(params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
    if params.kind == 'future':
        raise InvalidRequestError('Cursor in the future', error='FutureCursor')
    if params.kind == 'crash':
        raise RuntimeError(params.kind)

    for seq in range(params.count):
        yield lexicons.Event(seq=seq)


@pytest.fixture(params=['sync', 'async'])
def server(request: pytest.FixtureRequest) -> AnyServer:
    is_async: bool = request.param == 'async'
    server: AnyServer = AsyncXrpcServer() if is_async else XrpcServer()
    handlers: t.Dict[t.Any, t.Callable[..., t.Any]] = {
        lexicons.ECHO: _echo,
        lexicons.PING: _ping,
        lexicons.FAIL: _fail,
        lexicons.SAVE: _save,
        lexicons.CREATE: _create,
        lexicons.TOUCH: _touch,
        lexicons.UPLOAD: _upload,
        lexicons.UPLOAD_IMAGE: _upload,
    }
    for module, handler in handlers.items():
        server.add(module, handler)

    auth: t.Any = AsyncBearerAuth(_refuse_token_async) if is_async else BearerAuth(_refuse_token)
    server.add(lexicons.WHOAMI, _whoami, auth=auth)
    return server


def _get_error(response: XrpcResponse) -> t.Optional[str]:
    return None if response.status == 200 else read_json(response)['error']


@pytest.mark.parametrize(
    ('method', 'nsid', 'status', 'error'),
    [
        ('GET', 'com.example.ping', 200, None),
        ('GET', 'COM.Example.ping', 200, None),
        ('GET', 'com.example.Ping', 501, 'MethodNotImplemented'),
        ('GET', 'com.example.nope', 501, 'MethodNotImplemented'),
        ('POST', 'com.example.nope', 501, 'MethodNotImplemented'),
        ('OPTIONS', 'com.example.nope', 501, 'MethodNotImplemented'),
        ('GET', 'foo', 400, 'InvalidRequest'),
        ('GET', '', 400, 'InvalidRequest'),
        ('POST', 'com.example.ping', 405, 'InvalidRequest'),
        ('DELETE', 'com.example.ping', 405, 'InvalidRequest'),
        ('OPTIONS', 'com.example.ping', 405, 'InvalidRequest'),
        ('GET', 'com.example.create', 405, 'InvalidRequest'),
        ('PUT', 'com.example.create', 405, 'InvalidRequest'),
        ('POST', '_health', 405, 'InvalidRequest'),
    ],
)
def test_methods(server: AnyServer, method: str, nsid: str, status: int, error: t.Optional[str]) -> None:
    response = call(server, nsid, method=method)

    assert (response.status, _get_error(response)) == (status, error)
    assert response.headers['content-type'] == 'application/json'


@pytest.mark.parametrize(
    ('nsid', 'status'),
    [('com.example.ping', 200), ('com.example.echo', 400), ('com.example.create', 405), ('com.example.nope', 501)],
)
def test_head_has_the_headers_of_get(server: AnyServer, nsid: str, status: int) -> None:
    head, get = call(server, nsid, method='HEAD'), call(server, nsid)

    assert (head.status, head.body) == (status, b'')
    assert get.status == status
    assert head.headers == get.headers


@pytest.mark.parametrize(
    ('query', 'expected'),
    [
        ('name=a', {}),
        ('name=a&pageLimit=5', {'pageLimit': 5}),
        ('name=a&pageLimit=05', {'pageLimit': 5}),
        ('name=a&pageLimit=', {}),
        ('name=a&numbers=-0', {'numbers': [0]}),
        ('name=a&numbers=1&numbers=2', {'numbers': [1, 2]}),
        ('name=a&numbers=9007199254740991', {'numbers': [9007199254740991]}),
        ('name=a&flag=true', {'flag': True}),
        ('name=a&flag=false', {'flag': False}),
        ('name=a&flag=', {}),
        ('name=a&tags=x', {'tags': ['x']}),
        ('name=a&tags=', {}),
        ('name=a&actor=did:plc:abc', {'actor': 'did:plc:abc'}),
        ('name=a&extra=1', {}),
        ('name=a+b', {'name': 'a b'}),
        ('name=true', {'name': 'true'}),
        ('name=a;flag=true', {'name': 'a;flag=true'}),
        ('name=%F0%9F%A6%8B', {'name': '\N{BUTTERFLY}'}),
    ],
)
def test_accepted_params(server: AnyServer, query: str, expected: t.Dict[str, t.Any]) -> None:
    response = call(server, 'com.example.echo', query)

    assert response.status == 200
    assert read_json(response) == {'name': 'a', 'pageLimit': 50, **expected}


@pytest.mark.parametrize(
    'query',
    [
        '',
        'name=',
        'name=a&name=b',
        'name=a&pageLimit=0',
        'name=a&pageLimit=101',
        'name=a&pageLimit=x',
        'name=a&pageLimit=1.0',
        'name=a&pageLimit=1e1',
        'name=a&pageLimit=%2B5',
        'name=a&pageLimit=5&pageLimit=6',
        'name=a&flag=1',
        'name=a&flag=TRUE',
        'name=a&tags=1&tags=2&tags=3&tags=4',
        'name=a&numbers=x',
        'name=a&actor=abc',
    ],
)
def test_refused_params(server: AnyServer, query: str) -> None:
    response = call(server, 'com.example.echo', query)

    assert (response.status, _get_error(response)) == (400, 'InvalidRequest')


@pytest.mark.parametrize(
    ('body', 'status'),
    [
        (b'{"text":"a"}', 200),
        (b'{"text":"a","unknown":1}', 200),
        (b'{"text":"a","unknown":{"$bytes":"AA"}}', 200),
        (b'{"text":"a","author":null}', 400),
        (b'{"text":"a","author":"nope"}', 400),
        (b'{"text":"a","createdAt":"yesterday"}', 400),
        (b'{"text":1}', 400),
        (b'{"text":null}', 400),
        (b'{"text":"\\ud800"}', 400),
        (b'{"text":"' + b'a' * 301 + b'"}', 400),
        (b'{"text":"a","unknown":NaN}', 400),
        (b'{"text"', 400),
        (b'{}', 400),
        (b'', 400),
        (b'[]', 400),
        (b'null', 400),
        (b'"a"', 400),
    ],
)
def test_json_bodies(server: AnyServer, body: bytes, status: int) -> None:
    response = call(server, 'com.example.create', method='POST', body=body, headers=_JSON)

    assert (response.status, _get_error(response)) == (status, None if status == 200 else 'InvalidRequest')


@pytest.mark.parametrize(
    ('nsid', 'content_type', 'status'),
    [
        ('com.example.create', 'application/json; charset=utf-8', 200),
        ('com.example.create', 'APPLICATION/JSON', 200),
        ('com.example.create', 'text/plain', 400),
        ('com.example.create', 'application/ld+json', 400),
        ('com.example.create', 'application/jsonx', 400),
        ('com.example.create', 'json', 400),
        ('com.example.create', '', 400),
        ('com.example.create', None, 400),
        ('com.example.upload', 'text/plain', 200),
        ('com.example.upload', None, 200),
        ('com.example.uploadImage', 'image/png', 200),
        ('com.example.uploadImage', 'IMAGE/PNG', 200),
        ('com.example.uploadImage', 'video/mp4', 400),
        ('com.example.uploadImage', None, 400),
    ],
)
def test_content_types(server: AnyServer, nsid: str, content_type: t.Optional[str], status: int) -> None:
    headers: t.Dict[str, str] = {} if content_type is None else {'content-type': content_type}
    response = call(server, nsid, method='POST', body=b'{"text":"a"}', headers=headers)

    assert response.status == status


def test_unexpected_bodies(server: AnyServer) -> None:
    assert call(server, 'com.example.ping', body=b'x').status == 400
    assert call(server, 'com.example.touch', method='POST', body=b'{}', headers=_JSON).status == 400
    assert call(server, 'com.example.touch', method='POST', headers=_JSON).status == 200


def test_too_large_body(server: AnyServer) -> None:
    body = json.dumps({'text': 'a', 'unknown': 'a' * _MORE_THAN_THE_LIMIT}).encode()
    response = call(server, 'com.example.create', method='POST', body=body, headers=_JSON)

    assert (response.status, _get_error(response)) == (413, 'PayloadTooLarge')


def test_params_are_checked_before_the_body(server: AnyServer) -> None:
    response = call(server, 'com.example.save', method='POST', body=b'{', headers=_JSON)

    assert response.status == 400
    assert 'folder' in read_json(response)['message']


@pytest.mark.parametrize(
    ('kind', 'status', 'error'),
    [
        ('declared', 400, 'NoteLocked'),
        ('auth', 401, 'AuthenticationRequired'),
        ('crash', 500, 'InternalServerError'),
    ],
)
def test_errors_of_handlers(server: AnyServer, kind: str, status: int, error: str) -> None:
    response = call(server, 'com.example.fail', f'kind={kind}')

    assert (response.status, _get_error(response)) == (status, error)
    assert set(read_json(response)) == {'error', 'message'}


def test_missing_credentials(server: AnyServer) -> None:
    response = call(server, 'com.example.whoami')

    assert (response.status, _get_error(response)) == (401, 'AuthenticationRequired')
    assert response.headers['www-authenticate'].startswith('Bearer')


def test_subscription_without_websocket(server: AnyServer) -> None:
    server.add(lexicons.SUBSCRIBE, returning(()))
    response = call(server, 'com.example.subscribe', 'kind=a')

    assert (response.status, _get_error(response)) == (426, 'InvalidRequest')
    assert response.headers['upgrade'] == 'websocket'
    assert response.headers['connection'] == 'Upgrade'


class _Socket:
    """Client that reads everything and may say something itself."""

    def __init__(self, message: t.Optional[Frame] = None) -> None:
        self._message = message
        self.rejection: t.Optional[XrpcResponse] = None
        self.frames: t.List[Frame] = []
        self.ending: t.Optional[t.Tuple[int, str]] = None

    async def accept(self, subprotocol: t.Optional[str]) -> None: ...

    async def reject(self, response: XrpcResponse) -> None:
        self.rejection = response

    async def send(self, frame: Frame) -> None:
        self.frames.append(frame)

    async def receive(self) -> t.Optional[Frame]:
        if self._message is None:
            await asyncio.sleep(60)

        return self._message

    async def close(self, code: int, reason: str) -> None:
        self.ending = (code, reason)


def _connect(nsid: str, query: str, socket: _Socket) -> None:
    server = AsyncXrpcServer()
    server.add(lexicons.SUBSCRIBE, _subscribe)
    server.add(lexicons.PING, _ping)
    asyncio.run(server.connect(make_request(nsid, query, is_async=True), socket))


@pytest.mark.parametrize(
    ('query', 'frames', 'ending'),
    [
        (
            'kind=a&count=2',
            [b'\xa2atf#eventbop\x01\xa1cseq\x00', b'\xa2atf#eventbop\x01\xa1cseq\x01'],
            (1000, ''),
        ),
        (
            'kind=future',
            [b'\xa1bop \xa2eerrorlFutureCursorgmessagetCursor in the future'],
            (1008, 'FutureCursor'),
        ),
        (
            'kind=crash',
            [b'\xa1bop \xa2eerrorsInternalServerErrorgmessageuInternal Server Error'],
            (1011, 'InternalServerError'),
        ),
    ],
)
def test_frames_of_subscriptions(query: str, frames: t.List[bytes], ending: t.Tuple[int, str]) -> None:
    socket = _Socket()
    _connect('com.example.subscribe', query, socket)

    assert socket.frames == frames
    assert socket.ending == ending


@pytest.mark.parametrize('message', ['text', b'bytes'])
def test_subscriptions_accept_no_messages(message: Frame) -> None:
    socket = _Socket(message)
    _connect('com.example.subscribe', 'kind=a&count=1000000', socket)

    assert socket.frames[-1] == (
        b'\xa1bop \xa2eerrornInvalidRequestgmessagex)XRPC subscriptions do not accept messages'
    )
    assert socket.ending == (1003, 'InvalidRequest')


@pytest.mark.parametrize(
    ('nsid', 'query', 'status'),
    [
        ('com.example.subscribe', '', 400),
        ('com.example.subscribe', 'kind=a&count=x', 400),
        ('com.example.ping', '', 400),
        ('com.example.nope', '', 501),
    ],
)
def test_refused_connections(nsid: str, query: str, status: int) -> None:
    socket = _Socket()
    _connect(nsid, query, socket)

    assert socket.rejection is not None
    assert socket.rejection.status == status
    assert socket.frames == []
