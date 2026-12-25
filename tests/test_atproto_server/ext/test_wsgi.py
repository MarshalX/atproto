import atexit
import io
import socket
import sys
import typing as t
from operator import methodcaller
from types import SimpleNamespace
from wsgiref.util import is_hop_by_hop, setup_testing_defaults

import pytest
from atproto_server import XrpcRequest, XrpcResponse, XrpcServer
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.wsgi import WsgiBody, build_request, count_input

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.ext.helpers import add_subscription, create_server, get_wsgi_status
from tests.test_atproto_server.helpers import returning

Answer = t.Tuple[str, t.Dict[str, str], bytes]


def _call(server: XrpcServer, method: str, path: str, query: str = '') -> Answer:
    environ: t.Dict[str, t.Any] = {'REQUEST_METHOD': method, 'PATH_INFO': path, 'QUERY_STRING': query}
    setup_testing_defaults(environ)
    answers: t.List[t.Tuple[str, t.Dict[str, str]]] = []

    def start_response(status: str, headers: t.List[t.Tuple[str, str]]) -> None:
        answers.append((status, dict(headers)))

    body = b''.join(server.wsgi(subscriptions='skip')(environ, start_response))
    return (*answers[0], body)


@pytest.mark.parametrize('path', ['/nope', '/xrpc'])
def test_head_outside_of_xrpc_has_no_body(path: str) -> None:
    status, headers, body = _call(create_server(), 'HEAD', path)

    assert status == '404 Not Found'
    assert body == b''
    assert headers['content-length'] == str(len(_call(create_server(), 'GET', path)[2]))


def test_headers_of_the_connection_are_left_to_the_server() -> None:
    server = create_server()
    add_subscription(server)
    server.http_routes['/route'] = lambda _: XrpcResponse(200, {'keep-alive': 'timeout=5', 'x-a': 'b'})

    status, headers, _ = _call(server, 'GET', '/xrpc/com.example.subscribe', 'kind=a')
    assert status == '426 Upgrade Required'
    assert not any(map(is_hop_by_hop, headers))

    _, headers, _ = _call(server, 'GET', '/route')
    assert headers == {'x-a': 'b', 'content-length': '0'}


def _read_from(stream: t.BinaryIO) -> bytes:
    environ: t.Dict[str, t.Any] = {'wsgi.input': stream, 'CONTENT_LENGTH': '10'}
    setup_testing_defaults(environ)
    return t.cast('bytes', build_request(environ, '').read_chunk())


def test_part_of_a_body_is_read_as_soon_as_it_arrives() -> None:
    client, server = socket.socketpair()
    with client, server, server.makefile('rb') as stream:
        server.settimeout(5)
        client.sendall(b'abc')

        assert _read_from(stream) == b'abc'


def test_stream_without_read1_is_read() -> None:
    class Stream:
        read = io.BytesIO(b'abcdefghijkl').read

    assert _read_from(t.cast('t.BinaryIO', Stream())) == b'abcdefghij'


def _create_failing_environ(error: Exception, **environ: t.Any) -> t.Dict[str, t.Any]:
    class Stream:
        def read(self, size: int) -> bytes:
            raise error

    environ = {'wsgi.input': Stream(), 'wsgi.input_terminated': True, **environ}
    setup_testing_defaults(environ)
    return environ


class _ParseError(Exception):
    pass


@pytest.mark.parametrize('error', [ConnectionResetError(), ValueError('Bad chunk'), _ParseError()])
def test_broken_body_is_a_mistake_of_the_client(error: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, 'gunicorn.http.errors', SimpleNamespace(ParseException=_ParseError))

    with pytest.raises(InvalidRequestError):
        build_request(_create_failing_environ(error), '').read_chunk()


def test_mistake_of_the_server_stays_as_it_is() -> None:
    with pytest.raises(RuntimeError, match='Bug'):
        build_request(_create_failing_environ(RuntimeError('Bug')), '').read_chunk()


def test_body_without_a_marked_end_is_refused() -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(b'abc'), 'HTTP_TRANSFER_ENCODING': 'chunked'}
    setup_testing_defaults(environ)

    with pytest.raises(InvalidRequestError) as refusal:
        build_request(environ, '').read_chunk()

    assert refusal.value.status == 411


@pytest.mark.parametrize(
    'read',
    [
        methodcaller('read'),
        methodcaller('read1', 2),
        methodcaller('readline'),
        methodcaller('readlines'),
        methodcaller('readinto', bytearray(2)),
        list,
    ],
)
def test_any_read_before_the_server_is_noticed(read: t.Callable[[t.Any], object]) -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(b'a\nb'), 'CONTENT_LENGTH': '3'}
    setup_testing_defaults(environ)
    count_input(environ)
    assert environ['wsgi.input'].seekable()
    read(environ['wsgi.input'])

    with pytest.raises(RuntimeError, match='has read'):
        build_request(environ, '').read_chunk()


@pytest.mark.parametrize('body', [b'abc', b''])
def test_input_that_the_application_puts_back_is_read(body: bytes) -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body))}
    setup_testing_defaults(environ)
    count_input(environ)
    environ['wsgi.input'] = io.BytesIO(environ['wsgi.input'].read())

    assert build_request(environ, '').read_chunk() == body


def _read_lines(stream: t.Any) -> bytes:
    return b''.join(stream.readlines())


def _read_into(stream: t.Any) -> bytes:
    buffer = bytearray(10)
    size: int = stream.readinto(buffer)
    return bytes(buffer[:size])


class _Wrapper:
    """Input that middleware puts in place of another one."""

    def __init__(self, stream: t.Any) -> None:
        self._stream = stream

    def read(self, size: int = -1) -> bytes:
        return t.cast('bytes', self._stream.read(size))


@pytest.mark.parametrize('is_chunked', [False, True])
@pytest.mark.parametrize('read_before', [0, 2, 3])
def test_replacement_that_reads_the_input_misses_nothing_silently(read_before: int, is_chunked: bool) -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(b'abc'), 'wsgi.input_terminated': is_chunked}
    environ.update({'HTTP_TRANSFER_ENCODING': 'chunked'} if is_chunked else {'CONTENT_LENGTH': '3'})
    setup_testing_defaults(environ)
    count_input(environ)
    environ['wsgi.input'] = _Wrapper(environ['wsgi.input'])
    environ['wsgi.input'].read(read_before)
    read_chunk = build_request(environ, '').read_chunk

    if read_before:
        with pytest.raises(RuntimeError, match='has read'):
            read_chunk()
    else:
        assert read_chunk() == b'abc'


@pytest.mark.parametrize(
    'read',
    [
        methodcaller('read'),
        methodcaller('read', None),
        methodcaller('read', 10),
        methodcaller('read1'),
        methodcaller('readline'),
        _read_lines,
        _read_into,
    ],
)
def test_input_ends_where_the_client_declared(read: t.Callable[[t.Any], bytes]) -> None:
    client, server = socket.socketpair()
    with client, server, server.makefile('rb') as stream:
        server.settimeout(5)
        client.sendall(b'abc')
        environ: t.Dict[str, t.Any] = {'wsgi.input': stream, 'CONTENT_LENGTH': '3'}
        count_input(environ)

        assert read(environ['wsgi.input']) == b'abc'
        assert read(environ['wsgi.input']) == b''


def test_input_that_is_rewound_is_read() -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(b'abc'), 'CONTENT_LENGTH': '3'}
    setup_testing_defaults(environ)
    count_input(environ)
    environ['wsgi.input'].read()
    environ['wsgi.input'].seek(0)

    assert build_request(environ, '').read_chunk() == b'abc'


def test_input_is_counted_once() -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(b'abc'), 'CONTENT_LENGTH': '3'}
    setup_testing_defaults(environ)
    count_input(environ)
    environ['wsgi.input'].read(1)
    count_input(environ)

    with pytest.raises(RuntimeError, match='has read'):
        build_request(environ, '').read_chunk()


def test_body_that_is_shorter_than_its_length_is_a_mistake_of_the_client() -> None:
    environ: t.Dict[str, t.Any] = {'wsgi.input': io.BytesIO(b'abc'), 'CONTENT_LENGTH': '10'}
    setup_testing_defaults(environ)
    read_chunk = build_request(environ, '').read_chunk

    assert read_chunk() == b'abc'
    with pytest.raises(InvalidRequestError):
        read_chunk()


def test_lifespans_end_with_the_process(monkeypatch: pytest.MonkeyPatch) -> None:
    exits: t.List[t.Callable[[], None]] = []
    monkeypatch.setattr(atexit, 'register', exits.append)
    events: t.List[str] = []
    server = XrpcServer()

    @server.lifespan
    def lifespan() -> t.Iterator[None]:
        yield
        events.append('ended')

    for _ in range(2):
        _call(server, 'GET', '/xrpc/_health')
    assert events == []

    for end in exits:
        end()
    assert events == ['ended']


def test_closing_a_response_closes_its_source() -> None:
    class Source:
        is_closed = False

        def __iter__(self) -> t.Iterator[bytes]:
            return self

        def __next__(self) -> bytes:
            return b'part'

        def close(self) -> None:
            self.is_closed = True

    source = Source()
    request = XrpcRequest(method='GET', nsid='', headers={}, read_chunk=lambda: b'')
    body = WsgiBody(request, XrpcResponse(body=source).iter_body())

    assert next(body) == b'part'
    body.close()
    assert source.is_closed
    assert request.cancelled


def test_failure_to_start_a_response_closes_its_source() -> None:
    events: t.List[str] = []

    class Source(t.Iterator[bytes]):
        def __next__(self) -> bytes:
            return b'part'

        def close(self) -> None:
            events.append('closed')

    def start_response(*_: object) -> None:
        raise ValueError('Bad header')

    server = create_server()
    server.http_routes['/route'] = lambda _: XrpcResponse(body=Source())
    environ: t.Dict[str, t.Any] = {'PATH_INFO': '/route'}
    setup_testing_defaults(environ)
    with pytest.raises(ValueError, match='Bad header'):
        server.wsgi(subscriptions='skip')(environ, start_response)

    assert events == ['closed']


@pytest.mark.parametrize('length', ['1' * 19, '1' * 5000])
def test_absurd_length_is_a_mistake_of_the_client(length: str) -> None:
    server = XrpcServer()
    server.add(lexicons.UPLOAD, returning(None))
    environ: t.Dict[str, t.Any] = {
        'REQUEST_METHOD': 'POST',
        'PATH_INFO': '/xrpc/com.example.upload',
        'wsgi.input': io.BytesIO(b'abc'),
        'CONTENT_LENGTH': length,
    }
    count_input(environ)

    assert get_wsgi_status(server.wsgi(), environ) == '400'
