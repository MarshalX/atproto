"""Framework-neutral requests and responses."""

import asyncio
import contextlib
import inspect
import operator
import os
import re
import secrets
import stat
import time
import typing as t
from collections import abc
from http import HTTPStatus

import typing_extensions as te
from atproto_core._effects import run_in_thread
from atproto_core._timeouts import wait_for
from pydantic_core import to_json

from atproto_server._threads import iterate_in_thread, yield_to_others
from atproto_server.exceptions import InvalidRequestError, PayloadTooLargeError

READ_METHODS: t.Final = ('GET', 'HEAD')
CONTENT_TYPE_JSON: t.Final = 'application/json'
CONTENT_TYPE_BINARY: t.Final = 'application/octet-stream'

_FILE_CHUNK_SIZE: t.Final = 64 * 1024
_REDIRECT_STATUSES: t.Final = frozenset({301, 302, 303, 307, 308})

_HEADER_NAME_REGEX: t.Final = re.compile(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+")
_HEADER_VALUE_REGEX: t.Final = re.compile(r'[\t\x20-\x7e\x80-\xff]*')
_CONTENT_LENGTH_REGEX: t.Final = re.compile(r'[0-9]{1,18}')

BodyT_co = t.TypeVar('BodyT_co', covariant=True)

ReadChunk = t.Callable[[], bytes]
AsyncReadChunk = t.Callable[[], t.Awaitable[bytes]]
StreamErrorCallback = t.Callable[[Exception], t.Union[t.Awaitable[None], None]]

HeadersInit = t.Union['Headers', t.Mapping[str, str], t.Iterable[t.Tuple[str, str]]]


class Headers(abc.MutableMapping[str, str]):
    """HTTP headers: names are case-insensitive and may repeat.

    Args:
        headers: Initial headers.
    """

    __slots__ = ('_items',)

    def __init__(self, headers: HeadersInit = ()) -> None:
        self._items: t.List[t.Tuple[str, str]] = []
        if isinstance(headers, Headers):
            self._items.extend(headers._items)
            return

        pairs = headers
        if isinstance(headers, abc.Mapping):
            pairs = t.cast('t.Mapping[str, str]', headers).items()

        for name, value in t.cast('t.Iterable[t.Tuple[str, str]]', pairs):
            self.add(name, value)

    def add(self, name: str, value: str) -> None:
        """Add a value and keep the existing ones."""
        self._items.append((name.lower(), value))

    def get_all(self, name: str) -> t.List[str]:
        """Get every value of a header."""
        name = name.lower()
        return [value for key, value in self._items if key == name]

    def multi_items(self) -> t.List[t.Tuple[str, str]]:
        """Get every pair of a name and a value, repeated names included."""
        return list(self._items)

    def validate(self) -> None:
        """Check that the headers can be sent.

        Raises:
            :class:`ValueError`: A name or a value has a character that headers cannot carry.
        """
        for name, value in self._items:
            if not _HEADER_NAME_REGEX.fullmatch(name):
                raise ValueError('Invalid name of a header')
            if not _HEADER_VALUE_REGEX.fullmatch(value):
                raise ValueError(f'Invalid value of the header {name}')

    @te.override
    def __getitem__(self, name: str) -> str:
        values = self.get_all(name)
        if not values:
            raise KeyError(name)

        return ', '.join(values)

    @te.override
    def __setitem__(self, name: str, value: str) -> None:
        self._remove(name)
        self.add(name, value)

    @te.override
    def __delitem__(self, name: str) -> None:
        if name not in self:
            raise KeyError(name)

        self._remove(name)

    @te.override
    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and any(key == name.lower() for key, _ in self._items)

    @te.override
    def __iter__(self) -> t.Iterator[str]:
        return iter(dict(self._items))

    @te.override
    def __len__(self) -> int:
        return len(dict(self._items))

    @te.override
    def __repr__(self) -> str:
        return f'Headers({list(self)})'

    def _remove(self, name: str) -> None:
        name = name.lower()
        self._items = [item for item in self._items if item[0] != name]


class XrpcRequest:
    """Request as an adapter of a framework hands it to the server.

    Args:
        method: HTTP method.
        nsid: Last segment of the path, unquoted and without a trailing slash.
        headers: Request headers.
        read_chunk: Returns the next part of the body and ``b''`` at its end. An asynchronous server awaits it.
            It raises :class:`InvalidRequestError` when the client disconnects.
        query: Raw query string without the question mark.
        url: Full URL.
        client: Address of the client.
        raw: Request object of the framework.
    """

    __slots__ = ('cancelled', 'client', 'headers', 'id', 'method', 'nsid', 'query', 'raw', 'read_chunk', 'url')

    def __init__(
        self,
        *,
        method: str,
        nsid: str,
        headers: HeadersInit,
        read_chunk: t.Union[ReadChunk, AsyncReadChunk],
        query: str = '',
        url: str = '',
        client: t.Optional[str] = None,
        raw: object = None,
    ) -> None:
        self.method = method
        self.nsid = nsid
        self.headers = headers if isinstance(headers, Headers) else Headers(headers)
        self.read_chunk = read_chunk
        self.query = query
        self.url = url
        self.client = client
        self.raw = raw
        #: Whether the client is gone. Adapters set it.
        self.cancelled = False
        #: Identifier that the ``RequestId`` middleware gives.
        self.id: t.Optional[str] = None

    @te.override
    def __repr__(self) -> str:
        return f'XrpcRequest({self.method} {self.nsid})'


class _BodyMeter:
    """Checks a request body while it arrives."""

    def __init__(self, headers: Headers, max_size: int, timeout: float) -> None:
        self._max_size = max_size
        self._declared_size = _get_declared_size(headers)
        self._size = 0
        self._time_left = timeout

        if self._declared_size is not None and self._declared_size > max_size:
            raise PayloadTooLargeError

    @property
    def time_left(self) -> float:
        return self._time_left

    def add_waiting_time(self, seconds: float) -> None:
        self._time_left -= seconds
        if self._time_left <= 0:
            raise _slow_body_error()

    def add_chunk(self, chunk: bytes) -> None:
        self._size += len(chunk)
        if self._size > self._max_size:
            raise PayloadTooLargeError

        if self._declared_size is None:
            return

        is_complete = self._size == self._declared_size
        if self._size > self._declared_size or (not chunk and not is_complete):
            raise InvalidRequestError('Request body does not match Content-Length')


def _slow_body_error() -> InvalidRequestError:
    return InvalidRequestError('Request body took too long to arrive', status=HTTPStatus.REQUEST_TIMEOUT)


def _get_declared_size(headers: Headers) -> t.Optional[int]:
    if 'transfer-encoding' in headers:
        return None

    values = set(headers.get_all('content-length'))
    if not values:
        return None

    value = values.pop()
    if values or not _CONTENT_LENGTH_REGEX.fullmatch(value):
        raise InvalidRequestError('Invalid Content-Length')

    return int(value)


class BodyStream(t.Iterator[bytes]):
    """Request body that is read in parts.

    Reading raises :class:`PayloadTooLargeError` once the body exceeds the limit of the method.
    """

    def __init__(self, read_chunk: ReadChunk, meter: _BodyMeter) -> None:
        self._read_chunk = read_chunk
        self._meter = meter
        self._is_finished = False

    def read_chunk(self) -> bytes:
        """Read the next part, or ``b''`` at the end."""
        if self._is_finished:
            return b''

        started_at = time.monotonic()
        chunk = self._read_chunk()
        self._meter.add_waiting_time(time.monotonic() - started_at)
        self._meter.add_chunk(chunk)

        self._is_finished = not chunk
        return chunk

    def read(self) -> bytes:
        """Read everything that is left."""
        return b''.join(self)

    def save_to(self, path: t.Union[str, 'os.PathLike[str]']) -> int:
        """Write everything that is left to a file, which appears only when it is complete.

        Args:
            path: Path of the file. An existing file is replaced.

        Returns:
            :obj:`int`: Number of bytes written.
        """
        with _writing_to(path) as file:
            return sum(file.write(chunk) for chunk in self)

    @te.override
    def __next__(self) -> bytes:
        chunk = self.read_chunk()
        if not chunk:
            raise StopIteration

        return chunk


class AsyncBodyStream(t.AsyncIterator[bytes]):
    """Request body that is read in parts.

    Reading raises :class:`PayloadTooLargeError` once the body exceeds the limit of the method.
    """

    def __init__(self, read_chunk: AsyncReadChunk, meter: _BodyMeter) -> None:
        self._read_chunk = read_chunk
        self._meter = meter
        self._is_finished = False

    async def read_chunk(self) -> bytes:
        """Read the next part, or ``b''`` at the end."""
        if self._is_finished:
            return b''

        started_at = time.monotonic()
        try:
            chunk = await wait_for(self._read_chunk(), self._meter.time_left)
        except asyncio.TimeoutError:
            raise _slow_body_error() from None

        self._meter.add_waiting_time(time.monotonic() - started_at)
        self._meter.add_chunk(chunk)

        self._is_finished = not chunk
        return chunk

    async def read(self) -> bytes:
        """Read everything that is left."""
        return b''.join([chunk async for chunk in self])

    async def save_to(self, path: t.Union[str, 'os.PathLike[str]']) -> int:
        """Write everything that is left to a file, which appears only when it is complete.

        Args:
            path: Path of the file. An existing file is replaced.

        Returns:
            :obj:`int`: Number of bytes written.
        """
        size = 0
        with _writing_to(path) as file:
            async for chunk in self:
                size += await asyncio.to_thread(file.write, chunk)

        return size

    @te.override
    async def __anext__(self) -> bytes:
        chunk = await self.read_chunk()
        if not chunk:
            raise StopAsyncIteration

        return chunk


@contextlib.contextmanager
def _writing_to(path: t.Union[str, 'os.PathLike[str]']) -> t.Generator[t.BinaryIO, None, None]:
    target = os.path.realpath(path)
    temporary = os.path.join(os.path.dirname(target), f'.{secrets.token_hex(16)}.tmp')
    try:
        with open(temporary, 'xb') as file:
            yield file
        os.replace(temporary, target)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)
        raise


def create_body_stream(request: XrpcRequest, max_size: int, timeout: float) -> BodyStream:
    """Limit the body of a request to a synchronous server."""
    return BodyStream(t.cast('ReadChunk', request.read_chunk), _BodyMeter(request.headers, max_size, timeout))


def create_async_body_stream(request: XrpcRequest, max_size: int, timeout: float) -> AsyncBodyStream:
    """Limit the body of a request to an asynchronous server."""
    return AsyncBodyStream(t.cast('AsyncReadChunk', request.read_chunk), _BodyMeter(request.headers, max_size, timeout))


class Reply(t.Generic[BodyT_co]):
    """Result of a method together with response headers.

    Args:
        body: Result of the method.
        headers: Response headers.
        encoding: Content type. The one that the lexicon declares by default.
    """

    __slots__ = ('body', 'encoding', 'headers')

    def __init__(self, body: BodyT_co, *, headers: HeadersInit = (), encoding: t.Optional[str] = None) -> None:
        self.body = body
        self.headers = Headers(headers)
        self.encoding = encoding


class File:
    """File to answer a method with raw output.

    The path is opened as is. Never build it from a request without checking that it stays where it should.

    Args:
        path: Path of a regular file.
        headers: Response headers.
        encoding: Content type. The one that the lexicon declares by default. It is never guessed from the name.
    """

    __slots__ = ('encoding', 'headers', 'path')

    def __init__(
        self,
        path: t.Union[str, 'os.PathLike[str]'],
        *,
        headers: HeadersInit = (),
        encoding: t.Optional[str] = None,
    ) -> None:
        self.path = path
        self.headers = Headers(headers)
        self.encoding = encoding


class Redirect:
    """Redirect to another URL.

    Args:
        url: Target. Characters outside of ASCII must be percent-encoded.
        status: Status code of a redirect.
        headers: Response headers.

    Raises:
        :class:`ValueError`: The URL cannot be sent in a header, or the status is not a redirect.
    """

    __slots__ = ('headers', 'status', 'url')

    def __init__(self, url: str, *, status: int = 302, headers: HeadersInit = ()) -> None:
        if status not in _REDIRECT_STATUSES:
            raise ValueError(f'Status {status} is not a redirect')
        if not url.isascii() or not url.isprintable() or ' ' in url:
            raise ValueError('URL of a redirect must be percent-encoded')

        self.url = url
        self.status = status
        self.headers = Headers(headers)


def close_body(body: object) -> None:
    """Close an iterable that has ``close()``."""
    close = getattr(body, 'close', None)
    if callable(close):
        close()


async def close_body_async(body: object) -> None:
    """Close an iterable that has ``aclose()`` or ``close()``. A synchronous one is closed in a thread."""
    close = getattr(body, 'aclose', None)
    if callable(close):
        await close()
        return

    close = getattr(body, 'close', None)
    if callable(close):
        closed: object = close() if inspect.iscoroutinefunction(close) else await run_in_thread(close)
        if inspect.isawaitable(closed):
            await closed


class ResponseStream(t.Iterator[bytes]):
    """Response body that is sent in parts, without empty ones.

    Args:
        chunks: Parts of the body.
        on_error: Called with an exception that breaks the body, before it is raised.
    """

    def __init__(self, chunks: t.Iterable[bytes], on_error: t.Optional[StreamErrorCallback] = None) -> None:
        self._source = chunks
        self._chunks = iter(chunks)
        self._on_error = on_error
        self._on_close: t.Optional[t.Callable[[], None]] = None
        self._first_chunk: t.Optional[bytes] = None
        self._is_closed = False

    def start(self) -> None:
        """Get the first part, so that an early exception can still become an error response."""
        self._first_chunk = self._read_chunk()

    def on_close(self, function: t.Callable[[], None]) -> None:
        """Set what to do after the source is closed."""
        self._on_close = function

    def close(self) -> None:
        """Stop the source of the body. Another call does nothing."""
        if self._is_closed:
            return

        self._is_closed = True
        try:
            close_body(self._chunks)
            if self._source is not self._chunks:
                close_body(self._source)
        finally:
            if self._on_close is not None:
                self._on_close()

    @te.override
    def __next__(self) -> bytes:
        chunk, self._first_chunk = self._first_chunk, None
        if chunk is None:
            chunk = self._read_reported_chunk()
        if not chunk:
            raise StopIteration

        return chunk

    def _read_reported_chunk(self) -> bytes:
        try:
            return self._read_chunk()
        except Exception as e:
            if self._on_error is not None:
                self._on_error(e)
            raise

    def _read_chunk(self) -> bytes:
        for chunk in self._chunks:
            _check_chunk(chunk)
            if chunk:
                return chunk

        return b''


class AsyncResponseStream(t.AsyncIterator[bytes]):
    """Response body that is sent in parts, without empty ones.

    Args:
        chunks: Parts of the body. A synchronous iterable runs in a thread.
        on_error: Called with an exception that breaks the body, before it is raised.
    """

    def __init__(
        self,
        chunks: t.Union[t.Iterable[bytes], t.AsyncIterable[bytes]],
        on_error: t.Optional[StreamErrorCallback] = None,
    ) -> None:
        self._source = chunks
        self._iterator = chunks.__aiter__() if isinstance(chunks, abc.AsyncIterable) else iter(chunks)
        self._chunks: t.AsyncIterator[bytes] = (
            self._iterator if isinstance(self._iterator, abc.AsyncIterator) else iterate_in_thread(self._iterator)
        )
        self._on_error = on_error
        self._on_close: t.Optional[t.Callable[[], t.Awaitable[None]]] = None
        self._first_chunk: t.Optional[bytes] = None
        self._is_started = False
        self._is_closed = False

    async def start(self) -> None:
        """Get the first part, so that an early exception can still become an error response."""
        self._first_chunk = await self._read_chunk()

    def on_close(self, function: t.Callable[[], t.Awaitable[None]]) -> None:
        """Set what to do after the source is closed."""
        self._on_close = function

    async def close(self) -> None:
        """Stop the source of the body. Another call does nothing."""
        if self._is_closed:
            return

        self._is_closed = True
        try:
            # a generator that has not started ignores this, so it cannot close what it would read
            await close_body_async(self._chunks if self._is_started else self._iterator)
            if self._source is not self._iterator:
                await close_body_async(self._source)
        finally:
            if self._on_close is not None:
                await self._on_close()

    @te.override
    async def __anext__(self) -> bytes:
        chunk, self._first_chunk = self._first_chunk, None
        if chunk is None:
            await yield_to_others()
            chunk = await self._read_reported_chunk()
        if not chunk:
            raise StopAsyncIteration

        return chunk

    async def _read_reported_chunk(self) -> bytes:
        try:
            return await self._read_chunk()
        except Exception as e:
            if self._on_error is not None:
                reported = self._on_error(e)
                if inspect.isawaitable(reported):
                    await reported
            raise

    async def _read_chunk(self) -> bytes:
        self._is_started = True
        async for chunk in self._chunks:
            _check_chunk(chunk)
            if chunk:
                return chunk

        return b''


def _check_chunk(chunk: object) -> None:
    if not isinstance(chunk, bytes):
        raise TypeError(f'Response body must consist of bytes, not {type(chunk).__name__}')


ResponseBody = t.Union[bytes, t.Iterable[bytes], t.AsyncIterable[bytes]]


class XrpcResponse:
    """Response that an adapter sends.

    Args:
        status: HTTP status code.
        headers: Response headers.
        body: Whole body, or an iterable of its parts.
    """

    __slots__ = ('body', 'headers', 'status')

    def __init__(self, status: int = 200, headers: HeadersInit = (), body: ResponseBody = b'') -> None:
        # `HTTPStatus` formats as its name before Python 3.11
        self.status = operator.index(status)
        self.headers = Headers(headers)
        self.body = body

    @classmethod
    def from_json(cls, value: object, status: int = 200, headers: HeadersInit = ()) -> te.Self:
        """Create a response with a JSON body."""
        response = cls(status, headers, to_json(value))
        response.headers['content-type'] = CONTENT_TYPE_JSON
        return response

    def iter_body(self) -> ResponseStream:
        """Iterate over the body in a synchronous adapter, which closes the stream when it stops early."""
        if isinstance(self.body, ResponseStream):
            return self.body
        if isinstance(self.body, bytes):
            return ResponseStream([self.body])
        if isinstance(self.body, abc.AsyncIterable):
            raise TypeError('Synchronous server cannot send an asynchronous body')

        return ResponseStream(self.body)

    def aiter_body(self) -> AsyncResponseStream:
        """Iterate over the body in an asynchronous adapter, which closes the stream when it stops early."""
        if isinstance(self.body, AsyncResponseStream):
            return self.body

        return AsyncResponseStream([self.body] if isinstance(self.body, bytes) else self.body)

    @te.override
    def __repr__(self) -> str:
        return f'XrpcResponse({self.status})'


def check_http_method(request: XrpcRequest, allowed: t.Sequence[str]) -> None:
    """Refuse other HTTP methods with the status 405.

    Raises:
        :class:`InvalidRequestError`: The method is not allowed.
    """
    if request.method not in allowed:
        raise InvalidRequestError(
            'Method not allowed', status=HTTPStatus.METHOD_NOT_ALLOWED, headers={'allow': ', '.join(allowed)}
        )


def open_file(path: t.Union[str, 'os.PathLike[str]']) -> t.Tuple[t.BinaryIO, int]:
    """Open a regular file.

    Returns:
        :obj:`tuple`: The file and its size.

    Raises:
        :class:`OSError`: The path is not a regular file that can be read.
    """
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise OSError('Not a regular file')

    file = open(path, 'rb')  # noqa: SIM115
    return file, os.fstat(file.fileno()).st_size


def read_file(file: t.BinaryIO, size: int) -> t.Iterator[bytes]:
    """Read exactly the given number of bytes in parts, then close the file."""
    with file:
        while size:
            chunk = file.read(min(size, _FILE_CHUNK_SIZE))
            if not chunk:
                raise OSError('File became shorter while it was sent')

            size -= len(chunk)
            yield chunk
