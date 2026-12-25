import contextlib
import hashlib
import socket
import sys
import typing as t

import pytest

from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.conftest import RunningApp
from tests.test_atproto_server.conformance.harness import Feature, needs


def _chunks(size: int, count: int) -> t.Iterator[bytes]:
    for _ in range(count):
        yield b'a' * size


@contextlib.contextmanager
def _connect(app: RunningApp) -> t.Generator[socket.socket, None, None]:
    with socket.create_connection(app.address, timeout=10) as connection:
        yield connection


def _request(app: RunningApp, start: str, *headers: str) -> bytes:
    method, nsid = start.split(' ')
    lines = [f'{method} {app.mount}/xrpc/{nsid} HTTP/1.1', 'Host: localhost', 'Connection: close', *headers, '', '']
    return '\r\n'.join(lines).encode()


def _read_status(connection: socket.socket) -> int:
    with connection.makefile('rb') as file:
        return int(file.readline().split()[1])


@pytest.mark.parametrize(
    ('nsid', 'limit', 'content_type'),
    [
        ('com.example.create', application.JSON_LIMIT, 'application/json'),
        ('com.example.upload', application.RAW_LIMIT, 'image/png'),
        ('com.example.uploadStream', application.RAW_LIMIT, 'image/png'),
    ],
)
def test_declared_size_limit(app: RunningApp, nsid: str, limit: int, content_type: str) -> None:
    response = app.http.post(f'/xrpc/{nsid}', content=b' ' * (limit + 1), headers={'content-type': content_type})

    assert response.status_code == 413
    assert response.json()['error'] == 'PayloadTooLarge'


def test_body_of_the_largest_size(app: RunningApp) -> None:
    padding = b' ' * (application.JSON_LIMIT - len(b'{"text":"a"}'))
    json_response = app.http.post(
        '/xrpc/com.example.create', content=b'{"text":"a"}' + padding, headers={'content-type': 'application/json'}
    )
    raw_response = app.http.post('/xrpc/com.example.upload', content=b'a' * application.RAW_LIMIT)

    assert json_response.status_code == 200
    assert raw_response.status_code == 200


@needs(Feature.CHUNKED_REQUEST)
@pytest.mark.parametrize('nsid', ['com.example.upload', 'com.example.uploadStream'])
def test_chunked_body(app: RunningApp, nsid: str) -> None:
    response = app.http.post(f'/xrpc/{nsid}', content=_chunks(10_000, 5))

    assert response.json()['size'] == 50_000
    assert response.json()['sha256'] == hashlib.sha256(b'a' * 50_000).hexdigest()


@needs(Feature.CHUNKED_REQUEST)
@pytest.mark.parametrize('nsid', ['com.example.upload', 'com.example.uploadStream'])
def test_chunked_size_limit(app: RunningApp, nsid: str) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, f'POST {nsid}', 'Transfer-Encoding: chunked'))
        with contextlib.suppress(OSError):
            for _ in range(2 * application.RAW_LIMIT // 10_000):
                connection.sendall(b'2710\r\n' + b'a' * 10_000 + b'\r\n')

        try:
            status = _read_status(connection)
        except (ConnectionResetError, ConnectionAbortedError):
            # Windows drops an answer that was not read before the connection was closed
            if sys.platform != 'win32':
                raise
        else:
            assert status == 413


@needs(Feature.CHUNKED_REQUEST)
def test_unexpected_chunked_body(app: RunningApp) -> None:
    assert app.http.post('/xrpc/com.example.touch', content=_chunks(1, 1)).status_code == 400
    assert app.http.post('/xrpc/com.example.touch', content=_chunks(1, 0)).status_code == 200


@pytest.mark.parametrize('length', ['abc', '-1', '1, 2'])
def test_malformed_content_length(app: RunningApp, length: str) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, 'POST com.example.upload', f'Content-Length: {length}') + b'a')

        assert _read_status(connection) == 400


def test_body_shorter_than_declared(app: RunningApp) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, 'POST com.example.uploadStream', 'Content-Length: 10') + b'abc')
        connection.shutdown(socket.SHUT_WR)
        answer = connection.recv(65536)

    assert b'"size"' not in answer
    assert b' 200 ' not in answer.partition(b'\r\n')[0]


@needs(Feature.STREAMED_REQUEST)
def test_disconnect_is_not_the_end_of_a_body(app: RunningApp) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, 'POST com.example.uploadStream', 'Content-Length: 10') + b'def')
        app.probe.wait_for('part d')

    assert app.probe.events.get(timeout=10) == 'broken'
    assert app.probe.errors == []


@needs(Feature.STREAMED_REQUEST)
def test_body_reaches_the_handler_in_parts(app: RunningApp) -> None:
    def send() -> t.Iterator[bytes]:
        for _ in range(3):
            yield b'x' * 1_000
            # the first byte tells it from a late event of another test
            app.probe.wait_for('part x')

    response = app.http.post('/xrpc/com.example.uploadStream', content=send())

    assert response.json()['size'] == 3_000
    assert response.json()['parts'] >= 3


@needs(Feature.STREAMED_RESPONSE)
def test_response_reaches_the_client_in_parts(app: RunningApp) -> None:
    with app.http.stream('GET', '/xrpc/com.example.download?kind=steps') as response:
        parts = response.iter_raw()
        assert next(parts) == b'part-0;'
        app.probe.release.set()
        assert b''.join(parts) == b'part-1;part-2;'


def test_iterator_as_output(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.download?kind=parts&count=100')

    assert response.content == b''.join(f'part-{index};'.encode() for index in range(100))
    assert response.headers['content-type'] == 'application/octet-stream'


def test_exception_before_the_first_part_is_an_error_response(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.download?kind=early')

    assert response.status_code == 404
    assert response.json()['message'] == 'No such blob'


def test_exception_after_the_first_part_breaks_the_response(app: RunningApp) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, 'GET com.example.download?kind=late'))
        answer = b''
        while True:
            part = connection.recv(65536)
            if not part:
                break
            answer += part

    assert not answer.endswith(b'0\r\n\r\n')
    assert b'part-1' not in answer
    assert application.SECRET.encode() not in answer
    assert [type(error) for error in app.probe.errors] == [RuntimeError]


@needs(Feature.STREAMED_RESPONSE)
def test_disconnect_closes_a_response(app: RunningApp) -> None:
    with (
        pytest.raises(StopIteration),
        app.http.stream('GET', '/xrpc/com.example.download?kind=endless&count=1000000') as response,
    ):
        next(response.iter_raw())
        raise StopIteration

    app.probe.wait_for('closed')


@needs(Feature.STREAMED_RESPONSE)
def test_source_that_never_waits_leaves_time_for_others(app: RunningApp) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, 'GET com.example.download?kind=parts&count=5000000'))
        assert connection.recv(1000)

    assert app.http.get('/xrpc/com.example.ping').status_code == 200
    if sys.platform != 'win32' or sys.version_info >= (3, 10):
        # the event loop of Windows did not always report a lost connection before
        app.probe.wait_for('closed')


@needs(Feature.CANCELLATION)
def test_disconnect_cancels_a_handler(app: RunningApp) -> None:
    with _connect(app) as connection:
        connection.sendall(_request(app, 'GET com.example.wait'))
        app.probe.wait_for('started')

    app.probe.wait_for('cancelled')
    assert app.probe.errors == []
