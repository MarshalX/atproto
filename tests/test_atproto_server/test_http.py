import asyncio
import threading
import time
import typing as t
from pathlib import Path

import pytest
from atproto_server import BodyStream, File, Headers, Redirect, Reply, XrpcResponse
from atproto_server._threads import iterate_in_thread
from atproto_server.exceptions import InvalidRequestError, PayloadTooLargeError
from atproto_server.http import create_async_body_stream, create_body_stream

from tests.test_atproto_server.helpers import make_request


def test_headers_ignore_case_and_keep_repeated_values() -> None:
    headers = Headers({'Content-Type': 'a'})
    headers.add('SET-COOKIE', '1')
    headers.add('set-cookie', '2')

    assert headers['content-type'] == 'a'
    assert headers.get_all('Set-Cookie') == ['1', '2']
    headers['set-cookie'] = '3'
    assert headers.get_all('set-cookie') == ['3']
    del headers['content-TYPE']
    assert 'content-type' not in headers


@pytest.mark.parametrize(
    ('name', 'value'),
    [('x-a', 'b\r\nx: y'), ('x-a', 'b\n'), ('x-a', 'b\0'), ('x a', 'b'), ('x:a', 'b'), ('', 'b'), ('x-a', '\u20ac')],
)
def test_unsafe_headers_are_refused(name: str, value: str) -> None:
    with pytest.raises(ValueError, match='header') as error:
        Headers({name: value}).validate()

    assert not value or value not in str(error.value)


@pytest.mark.parametrize('url', ['https://a.example/\r\nx: y', 'https://a.example/\n'])
def test_unsafe_redirect_never_reaches_the_client(url: str) -> None:
    with pytest.raises(ValueError):
        XrpcResponse(302, {'location': Redirect(url).url}).headers.validate()


def _open(chunks: t.Sequence[bytes], length: t.Optional[str], max_size: int = 10) -> t.Any:
    request = make_request('com.example.upload', headers={} if length is None else {'content-length': length})
    left = list(chunks)
    request.read_chunk = lambda: left.pop(0) if left else b''
    return create_body_stream(request, max_size, 5)


@pytest.mark.parametrize('length', [None, '5'])
def test_body_is_read_in_parts(length: t.Optional[str]) -> None:
    assert list(_open([b'abc', b'de'], length)) == [b'abc', b'de']
    assert _open([b'abc', b'de'], length).read() == b'abcde'


@pytest.mark.parametrize('length', ['4', '6'])
def test_body_must_match_its_length(length: str) -> None:
    with pytest.raises(InvalidRequestError, match='Content-Length'):
        _open([b'abc', b'de'], length).read()


def test_size_of_a_body_is_limited() -> None:
    with pytest.raises(PayloadTooLargeError):
        _open([], '11')
    with pytest.raises(PayloadTooLargeError):
        _open([b'a' * 6] * 2, None).read()


@pytest.mark.parametrize('length', ['', '-1', '+1', '1_0', '\u0661', '1' * 40, '1, 1'])
def test_malformed_length_is_refused(length: str) -> None:
    with pytest.raises((InvalidRequestError, PayloadTooLargeError)):
        _open([], length)


def test_body_is_saved_to_a_file(tmp_path: Path) -> None:
    path = tmp_path / 'blob'

    assert _open([b'abc', b'de'], None).save_to(path) == 5
    assert path.read_bytes() == b'abcde'


def test_incomplete_file_is_removed(tmp_path: Path) -> None:
    path = tmp_path / 'blob'
    request = make_request('com.example.upload', body=b'a' * 11, is_async=True)

    with pytest.raises(PayloadTooLargeError):
        _open([b'a' * 6] * 2, None).save_to(path)
    with pytest.raises(PayloadTooLargeError):
        asyncio.run(create_async_body_stream(request, 10, 5).save_to(path))

    assert list(tmp_path.iterdir()) == []


def test_failed_save_keeps_the_existing_file(tmp_path: Path) -> None:
    path = tmp_path / 'blob'
    path.write_bytes(b'old')
    request = make_request('com.example.upload', body=b'a' * 11, is_async=True)

    with pytest.raises(PayloadTooLargeError):
        _open([b'a' * 6] * 2, None).save_to(path)
    with pytest.raises(PayloadTooLargeError):
        asyncio.run(create_async_body_stream(request, 10, 5).save_to(path))

    assert path.read_bytes() == b'old'
    assert _open([b'new'], None).save_to(path) == 3
    assert path.read_bytes() == b'new'
    assert list(tmp_path.iterdir()) == [path]


def test_repeated_length_must_be_the_same() -> None:
    def open_body(*lengths: str) -> BodyStream:
        request = make_request('com.example.upload', body=b'abc')
        for length in lengths:
            request.headers.add('content-length', length)

        return create_body_stream(request, 10, 5)

    assert open_body('3', '3').read() == b'abc'
    for lengths in (('3', '4'), ('4', '3')):
        with pytest.raises(InvalidRequestError, match='Content-Length'):
            open_body(*lengths)


@pytest.mark.usefixtures('clock')
def test_slow_reads_of_a_body_time_out() -> None:
    request = make_request('com.example.upload')

    def read_slowly() -> bytes:
        time.sleep(0.03)
        return b'a'

    request.read_chunk = read_slowly
    with pytest.raises(InvalidRequestError) as error:
        create_body_stream(request, 1_000, 0.1).read()

    assert error.value.status == 408


def test_thread_finishes_its_step_before_the_generator_is_closed() -> None:
    events: t.List[str] = []
    is_running = threading.Event()

    def generate() -> t.Iterator[int]:
        try:
            is_running.set()
            time.sleep(0.1)
            events.append('step')
            yield 1
        finally:
            events.append('closed')

    async def stop_early() -> None:
        items = iterate_in_thread(generate())
        first = asyncio.ensure_future(items.__anext__())
        await asyncio.to_thread(is_running.wait, 10)
        first.cancel()
        await asyncio.gather(first, return_exceptions=True)
        assert events == ['step', 'closed']

    asyncio.run(stop_early())


def test_reply_and_file_keep_what_the_handler_chose() -> None:
    assert Reply(b'a', encoding='image/png').encoding == 'image/png'
    assert File('a').encoding is None
