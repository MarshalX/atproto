"""WSGI application."""

import atexit
import io
import sys
import typing as t
from http import HTTPStatus
from wsgiref.util import is_hop_by_hop, request_uri

import typing_extensions as te

from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext._http import (
    BODY_CHUNK_SIZE,
    SubscriptionsMode,
    body_already_read,
    check_subscriptions,
    client_disconnected,
    get_nsid,
    not_found,
)
from atproto_server.http import Headers, ReadChunk, ResponseStream, XrpcRequest, XrpcResponse, close_body

if t.TYPE_CHECKING:
    from atproto_server.server import XrpcServer

Environ = t.Dict[str, t.Any]
StartResponse = t.Callable[..., t.Any]

_HEADER_PREFIX: t.Final = 'HTTP_'
_MAX_LENGTH_DIGITS: t.Final = 18
_INPUT_KEY: t.Final = 'atproto_server.input'
_UNPREFIXED_HEADERS: t.Final = ('CONTENT_TYPE', 'CONTENT_LENGTH')


class WsgiLifespan:
    """Lifespans of a server under WSGI, which does not tell when serving starts and ends.

    They start with the first request, when a server that forks has already created its workers.
    """

    def __init__(self, server: 'XrpcServer[t.Any]') -> None:
        self._server = server
        self._is_started = False

    def start(self) -> None:
        """Start the lifespans unless they run. Call it before every request."""
        if self._is_started:
            return

        self._server.startup()
        atexit.register(self._server.shutdown)
        self._is_started = True


class WsgiApp:
    """WSGI application of a server. Create it with :meth:`XrpcServer.wsgi`."""

    def __init__(self, server: 'XrpcServer[t.Any]', *, prefix: str, subscriptions: SubscriptionsMode) -> None:
        check_subscriptions(server, subscriptions)
        self._server = server
        self._prefix = prefix.rstrip('/')
        self._lifespan = WsgiLifespan(server)

    def __call__(self, environ: Environ, start_response: StartResponse) -> t.Iterable[bytes]:
        self._lifespan.start()
        return self.serve(environ, start_response)

    def serve(self, environ: Environ, start_response: StartResponse) -> t.Iterable[bytes]:
        """Answer one request without starting the lifespans."""
        path = environ.get('PATH_INFO', '').encode('latin-1').decode('utf-8', 'replace')
        if path in self._server.http_routes:
            request = build_request(environ, '')
            return send_response(request, self._server.handle_http_route(path, request), start_response)

        nsid = get_nsid(path, self._prefix)
        request = build_request(environ, nsid or '')
        response = not_found(request.method) if nsid is None else self._server.handle(request)
        return send_response(request, response, start_response)


class _CountedInput:
    """Request body that counts what is read from it, and ends where the client declared."""

    def __init__(self, stream: t.Any, length: t.Optional[int], is_unmarked: bool) -> None:
        self._stream = stream
        self._length = length
        self._is_lost = False
        self.is_unmarked = is_unmarked
        self.size = 0

    def refuse(self) -> None:
        """Fail from now on, as a stream in place of this one would miss what was already read."""
        self._is_lost = True

    def read(self, *args: int) -> bytes:
        return self._count(self._stream.read(*self._clip(args)))

    def read1(self, *args: int) -> bytes:
        return self._count(getattr(self._stream, 'read1', self._stream.read)(*self._clip(args)))

    def readline(self, *args: int) -> bytes:
        return self._count(self._stream.readline(*self._clip(args)))

    def readlines(self, *_: int) -> t.List[bytes]:
        return list(self)

    def readinto(self, buffer: te.Buffer) -> int:
        target = memoryview(buffer)
        chunk = self.read(len(target))
        target[: len(chunk)] = chunk
        return len(chunk)

    def seek(self, *args: int) -> int:
        self._stream.seek(*args)
        position: int = self._stream.tell()
        self.size = position
        return position

    def __iter__(self) -> t.Iterator[bytes]:
        return iter(self.readline, b'')

    def __getattr__(self, name: str) -> t.Any:
        return getattr(self._stream, name)

    def _clip(self, args: t.Tuple[int, ...]) -> t.Tuple[int, ...]:
        if self._is_lost:
            raise body_already_read()
        if self._length is None:
            return args

        left = max(self._length - self.size, 0)
        size = args[0] if args else -1
        return (left if size is None or size < 0 else min(size, left),)

    def _count(self, chunk: bytes) -> bytes:
        self.size += len(chunk)
        return chunk


def count_input(environ: Environ) -> None:
    """Count what is read from the request body, so that the server notices when a part of it is gone.

    An adapter calls it before the hooks of the application can read.
    """
    if _INPUT_KEY not in environ:
        is_marked = environ.get('wsgi.input_terminated') or 'HTTP_TRANSFER_ENCODING' in environ
        length = None if is_marked else _get_declared_length(environ)
        environ[_INPUT_KEY] = environ['wsgi.input'] = _CountedInput(
            environ['wsgi.input'], length, _is_unmarked(environ)
        )


def build_request(environ: Environ, nsid: str, body: t.Optional[t.BinaryIO] = None) -> XrpcRequest:
    """Create the neutral request from a WSGI environment.

    Args:
        environ: WSGI environment.
        nsid: Called method.
        body: Request body that the framework has kept after the application read it.
    """
    headers = Headers(
        (name[len(_HEADER_PREFIX) :].replace('_', '-'), value)
        for name, value in environ.items()
        if name.startswith(_HEADER_PREFIX)
    )
    for name in _UNPREFIXED_HEADERS:
        if environ.get(name):
            headers.add(name.replace('_', '-'), environ[name])

    return XrpcRequest(
        method=environ['REQUEST_METHOD'],
        nsid=nsid,
        headers=headers,
        read_chunk=_choose_reader(environ, body),
        query=environ.get('QUERY_STRING', ''),
        url=request_uri(environ),
        client=environ.get('REMOTE_ADDR') or None,
        raw=environ,
    )


def has_body(environ: Environ) -> bool:
    """Tell whether the client announced a request body."""
    return 'HTTP_TRANSFER_ENCODING' in environ or environ.get('CONTENT_LENGTH', '') not in ('', '0')


def _choose_reader(environ: Environ, body: t.Optional[t.BinaryIO]) -> ReadChunk:
    counted: t.Optional[_CountedInput] = environ.get(_INPUT_KEY)
    size = _measure(body)
    if counted is not None and counted.is_unmarked and body is not None and not size:
        # a framework takes a body without a marked end for an empty one
        return _refuse_unmarked_body

    if counted is not None and counted.size > size:
        if body is not None or environ['wsgi.input'] is counted:
            return _refuse_lost_body

        counted.refuse()

    return _create_reader(environ) if body is None else lambda: _read(body, BODY_CHUNK_SIZE)


def _measure(body: t.Optional[t.BinaryIO]) -> int:
    if body is None:
        return 0

    body.seek(0, io.SEEK_END)
    size = body.tell()
    body.seek(0)
    return size


def _is_unmarked(environ: Environ) -> bool:
    """Tell whether the end of the request body is unknown, as the WSGI server neither declares nor marks it."""
    return 'HTTP_TRANSFER_ENCODING' in environ and not environ.get('wsgi.input_terminated')


def _get_declared_length(environ: Environ) -> int:
    declared = environ.get('CONTENT_LENGTH') or ''
    return int(declared[:_MAX_LENGTH_DIGITS]) if declared.isdecimal() else 0


def _create_reader(environ: Environ) -> ReadChunk:
    stream: t.BinaryIO = environ['wsgi.input']
    if _is_unmarked(environ):
        return _refuse_unmarked_body

    is_declared = bool(environ.get('CONTENT_LENGTH'))
    if environ.get('wsgi.input_terminated') and ('HTTP_TRANSFER_ENCODING' in environ or not is_declared):
        return lambda: _read(stream, BODY_CHUNK_SIZE)

    left = _get_declared_length(environ)

    def read_chunk() -> bytes:
        nonlocal left
        if not left:
            return b''

        chunk = _read(stream, min(left, BODY_CHUNK_SIZE))
        if not chunk:
            raise client_disconnected()

        left -= len(chunk)
        return chunk

    return read_chunk


def _read(stream: t.BinaryIO, size: int) -> bytes:
    try:
        # `read` waits until the whole block arrives
        read: t.Callable[[int], bytes] = getattr(stream, 'read1', stream.read)
        return read(size)
    except OSError:
        raise client_disconnected() from None
    except _get_parsing_errors():
        raise InvalidRequestError('Malformed request body') from None


def _get_parsing_errors() -> t.Tuple[t.Type[Exception], ...]:
    """Get what WSGI servers raise for a malformed chunk: Cheroot a :class:`ValueError`, Gunicorn its own error."""
    gunicorn = sys.modules.get('gunicorn.http.errors')
    return (ValueError,) if gunicorn is None else (ValueError, gunicorn.ParseException)


def _refuse_lost_body() -> bytes:
    raise body_already_read()


def _refuse_unmarked_body() -> bytes:
    raise InvalidRequestError('Request body needs Content-Length', status=HTTPStatus.LENGTH_REQUIRED)


def send_response(request: XrpcRequest, response: XrpcResponse, start_response: StartResponse) -> t.Iterable[bytes]:
    """Send a response through WSGI."""
    body = [response.body] if isinstance(response.body, bytes) else WsgiBody(request, response.iter_body())
    try:
        start_response(f'{response.status} {_get_reason(response.status)}', get_headers(response))
    except BaseException:
        close_body(body)
        raise

    return body


def get_headers(response: XrpcResponse) -> t.List[t.Tuple[str, str]]:
    """Get the headers that a WSGI application may send. Those of the connection belong to the server."""
    return [(name, value) for name, value in response.headers.multi_items() if not is_hop_by_hop(name)]


def _get_reason(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return 'Unknown'


class WsgiBody(t.Iterator[bytes]):
    """Response body in parts, for a WSGI server to iterate and close."""

    def __init__(self, request: XrpcRequest, stream: ResponseStream) -> None:
        self._request = request
        self._stream = stream
        self._is_finished = False

    @te.override
    def __next__(self) -> bytes:
        try:
            return next(self._stream)
        except StopIteration:
            self._is_finished = True
            # Bottle drops an empty body without closing it
            self.close()
            raise

    def close(self) -> None:
        """Stop the source of the body. A WSGI server calls it at the end and when the client disconnects."""
        self._request.cancelled = not self._is_finished
        self._stream.close()
