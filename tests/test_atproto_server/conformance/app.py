"""The application that every adapter serves."""

import asyncio
import functools
import hashlib
import os
import queue
import threading
import time
import typing as t
from dataclasses import dataclass, field

import typing_extensions as te
from atproto_client.exceptions import NetworkError
from atproto_server import (
    AsyncBodyStream,
    AsyncCallNext,
    AsyncXrpcServer,
    BodyStream,
    CallNext,
    Context,
    File,
    Limits,
    Redirect,
    Reply,
    XrpcRequest,
    XrpcResponse,
    XrpcServer,
)
from atproto_server.auth import AsyncAuth, Auth
from atproto_server.exceptions import (
    AuthRequiredError,
    ForbiddenError,
    InvalidRequestError,
    MissingCredentialsError,
    NotFoundError,
    PayloadTooLargeError,
    RateLimitedError,
    UpstreamError,
    XrpcServerError,
)
from atproto_server.routing import DEFAULT_STREAM_TIMEOUT

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.conformance.harness import AnyServer

JSON_LIMIT: t.Final = 2_000
RAW_LIMIT: t.Final = 200_000
JSON_DEPTH: t.Final = 10
STREAM_BUFFER: t.Final = 64 * 1024

TOKEN: t.Final = 'secret-token'  # noqa: S105
DID: t.Final = 'did:plc:alice'
DID_DOCUMENT: t.Final = {'id': 'did:web:example.com'}
SECRET: t.Final = 'password-of-the-database'  # noqa: S105

ERRORS: t.Final[t.Dict[str, t.Callable[[], Exception]]] = {
    'invalid': lambda: InvalidRequestError('Wrong'),
    'declared': lambda: InvalidRequestError('Note is locked', error='NoteLocked'),
    'auth': lambda: AuthRequiredError('Log in'),
    'forbidden': lambda: ForbiddenError('Not yours'),
    'missing': lambda: NotFoundError('No such note'),
    'large': lambda: PayloadTooLargeError('Too big'),
    'rate': lambda: RateLimitedError(limit=10, remaining=0, reset_at=1_700_000_000, policy='10;w=60', retry_after=7),
    'upstream': lambda: UpstreamError(SECRET),
    'client': lambda: NetworkError(),
    'status': lambda: XrpcServerError('Conflict', error='Conflict', status=409),
    'crash': lambda: RuntimeError(SECRET),
    'mapped': lambda: LookupError(SECRET),
    'unavailable': lambda: XrpcServerError(SECRET, status=503),
}


@dataclass
class Probe:
    """What happened inside of the application."""

    file: str
    events: 'queue.Queue[str]' = field(default_factory=queue.Queue)
    release: threading.Event = field(default_factory=threading.Event)
    errors: t.List[Exception] = field(default_factory=list)
    requests: t.List[XrpcRequest] = field(default_factory=list)

    def wait_for(self, event: str) -> None:
        """Wait until the application reports an event and drop the earlier ones."""
        while self.events.get() != event:
            pass


def _check_token(request: XrpcRequest) -> str:
    header = request.headers.get('authorization')
    if header is None:
        raise MissingCredentialsError
    if header != f'Bearer {TOKEN}':
        raise AuthRequiredError('Unknown token', error='InvalidToken')

    return DID


class TokenAuth(Auth[str]):
    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return _check_token(request)


class AsyncTokenAuth(AsyncAuth[str]):
    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        await asyncio.sleep(0)
        return _check_token(request)


def build_server(probe: Probe, *, is_async: bool, stream_timeout: float = DEFAULT_STREAM_TIMEOUT) -> AnyServer:
    """Create the server under test."""
    limits = Limits(
        json_body=JSON_LIMIT,
        raw_body=RAW_LIMIT,
        json_depth=JSON_DEPTH,
        query_length=1_000,
        body_timeout=30,
        stream_buffer=STREAM_BUFFER,
        stream_timeout=stream_timeout,
    )

    def on_error(error: Exception, _: t.Optional[Context[t.Any]]) -> None:
        probe.errors.append(error)

    server_type = AsyncXrpcServer if is_async else XrpcServer
    server = server_type(limits=limits, on_error=on_error, validate_output='raise')
    _register(server, probe)

    server.http_routes['/.well-known/did.json'] = lambda _: XrpcResponse.from_json(DID_DOCUMENT)
    server.exception_handler(LookupError)(lambda _: NotFoundError('Mapped'))
    return server


def _summarize(data: bytes, parts: t.Optional[int] = None) -> lexicons.UploadResponse:
    return lexicons.UploadResponse(size=len(data), sha256=hashlib.sha256(data).hexdigest(), parts=parts)


def _register(server: AnyServer, probe: Probe) -> None:
    auth: t.Any = AsyncTokenAuth() if server.is_async else TokenAuth()
    plain = _PlainHandlers(probe)
    streaming: t.Any = _AsyncHandlers(probe) if server.is_async else _SyncHandlers(probe)

    handlers: t.Dict[t.Any, t.Callable[..., t.Any]] = {
        lexicons.ECHO: plain.echo,
        lexicons.PING: plain.ping,
        lexicons.FAIL: plain.fail,
        lexicons.SAVE: plain.save,
        lexicons.CREATE: plain.create,
        lexicons.TOUCH: plain.touch,
        lexicons.UPLOAD: plain.upload,
        lexicons.UPLOAD_IMAGE: plain.upload,
    }
    for module, handler in handlers.items():
        server.add(module, _to_async(handler) if server.is_async else handler)

    server.add(lexicons.PROTECTED, _to_async(plain.upload) if server.is_async else plain.upload, auth=auth)
    # stays a plain function in the asynchronous server as well
    server.add(lexicons.WHOAMI, plain.whoami, auth=auth.optional())

    server.add(lexicons.DOWNLOAD, streaming.download)
    server.add(lexicons.UPLOAD_STREAM, streaming.upload_stream, stream=True)
    server.add(lexicons.WAIT, streaming.wait)
    server.add(lexicons.SUBSCRIBE, streaming.subscribe)
    server.add(lexicons.SUBSCRIBE_JSON, streaming.subscribe_json, auth=auth)
    server.middleware(streaming.add_header)


def _to_async(handler: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    @functools.wraps(handler)
    async def async_handler(*args: t.Any) -> t.Any:
        await asyncio.sleep(0)
        return handler(*args)

    return async_handler


class _PlainHandlers:
    """Handlers that neither wait nor stream."""

    def __init__(self, probe: Probe) -> None:
        self._probe = probe

    def echo(self, params: lexicons.EchoParams, ctx: Context[None]) -> lexicons.EchoResponse:
        return lexicons.EchoResponse(
            name=params.name,
            page_limit=params.page_limit,
            flag=params.flag,
            tags=params.tags,
            numbers=params.numbers,
            actor=params.actor,
        )

    def ping(self, ctx: Context[None]) -> Reply[lexicons.PingResponse]:
        self._probe.requests.append(ctx.request)
        ctx.response_headers['x-context'] = 'yes'
        return Reply(lexicons.PingResponse(message='pong'), headers=[('x-reply', 'one'), ('x-reply', 'two')])

    def fail(self, params: lexicons.KindParams, ctx: Context[None]) -> lexicons.PingResponse:
        if params.kind == 'header':
            ctx.response_headers['x-bad'] = 'a\r\nx-injected: 1'
        if params.kind == 'output':
            return lexicons.PingResponse(message='', actor=SECRET)
        if params.kind in ERRORS:
            error = ERRORS[params.kind]()
            raise error

        return lexicons.PingResponse(message='fine')

    def save(self, params: lexicons.NoteParams, data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
        return lexicons.NoteResponse(folder=params.folder, text=data.text)

    def create(self, data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
        return lexicons.NoteResponse(text=data.text)

    def touch(self, ctx: Context[None]) -> None:
        self._probe.events.put('touched')

    def upload(self, data: bytes, ctx: Context[None]) -> lexicons.UploadResponse:
        return _summarize(data)

    def whoami(self, ctx: Context[t.Optional[str]]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message='known' if ctx.auth else 'anonymous', actor=ctx.auth)


def _download_at_once(params: lexicons.KindParams, probe: Probe) -> t.Any:
    if params.kind == 'bytes':
        return Reply(b'\x00\xff' * 10, encoding='image/png')
    if params.kind == 'file':
        return File(probe.file, encoding='video/mp4', headers={'x-file': 'yes'})
    if params.kind == 'no-file':
        return File(os.path.join(os.path.dirname(probe.file), SECRET))
    if params.kind == 'redirect':
        return Redirect('https://cdn.example.com/blob?a=b%20c')

    return None


class _SyncHandlers:
    def __init__(self, probe: Probe) -> None:
        self._probe = probe

    def add_header(self, ctx: Context[object], call_next: CallNext) -> XrpcResponse:
        response = call_next(ctx)
        response.headers['x-middleware'] = ctx.method.nsid
        return response

    def download(self, params: lexicons.KindParams, ctx: Context[None]) -> t.Any:
        return _download_at_once(params, self._probe) or self._stream(params)

    def _stream(self, params: lexicons.KindParams) -> t.Iterator[bytes]:
        if params.kind == 'early':
            raise NotFoundError('No such blob')

        try:
            for index in range(params.count):
                yield f'part-{index};'.encode()
                if params.kind == 'late':
                    raise RuntimeError(SECRET)
                if params.kind == 'steps':
                    assert self._probe.release.wait()
                if params.kind == 'endless':
                    time.sleep(0.01)
        finally:
            self._probe.events.put('closed')

    def upload_stream(self, data: BodyStream, ctx: Context[None]) -> lexicons.UploadResponse:
        parts = []
        try:
            for part in data:
                parts.append(part)
                self._probe.events.put(f'part {part[:1].decode()}')
        except BaseException:
            self._probe.events.put('broken')
            raise

        self._probe.events.put('complete')
        return _summarize(b''.join(parts), len(parts))

    def wait(self, ctx: Context[None]) -> lexicons.PingResponse:
        self._probe.events.put('started')
        while not ctx.cancelled:
            time.sleep(0.01)

        self._probe.events.put('cancelled')
        return lexicons.PingResponse(message='late')

    def subscribe(self, params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[lexicons.Event]:
        try:
            _fail_subscription(params)
            for seq in range(params.count):
                yield lexicons.Event(seq=seq, text='x' * 10_000 if params.kind == 'big' else None)
            while params.kind == 'open' and not ctx.cancelled:
                time.sleep(0.01)
        finally:
            self._probe.events.put('closed')

    def subscribe_json(self, ctx: Context[str]) -> t.Iterator[lexicons.Notice]:
        yield lexicons.Notice(seq=1)


class _AsyncHandlers:
    def __init__(self, probe: Probe) -> None:
        self._probe = probe

    async def add_header(self, ctx: Context[object], call_next: AsyncCallNext) -> XrpcResponse:
        response = await call_next(ctx)
        response.headers['x-middleware'] = ctx.method.nsid
        return response

    async def download(self, params: lexicons.KindParams, ctx: Context[None]) -> t.Any:
        return _download_at_once(params, self._probe) or self._stream(params)

    async def _stream(self, params: lexicons.KindParams) -> t.AsyncIterator[bytes]:
        if params.kind == 'early':
            raise NotFoundError('No such blob')

        try:
            for index in range(params.count):
                yield f'part-{index};'.encode()
                if params.kind == 'late':
                    raise RuntimeError(SECRET)
                if params.kind == 'steps':
                    assert await asyncio.to_thread(self._probe.release.wait)
                if params.kind == 'endless':
                    await asyncio.sleep(0.01)
        finally:
            self._probe.events.put('closed')

    async def upload_stream(self, data: AsyncBodyStream, ctx: Context[None]) -> lexicons.UploadResponse:
        parts = []
        try:
            async for part in data:
                parts.append(part)
                self._probe.events.put(f'part {part[:1].decode()}')
        except BaseException:
            self._probe.events.put('broken')
            raise

        self._probe.events.put('complete')
        return _summarize(b''.join(parts), len(parts))

    async def wait(self, ctx: Context[None]) -> lexicons.PingResponse:
        self._probe.events.put('started')
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            self._probe.events.put('cancelled')
            raise

        return lexicons.PingResponse(message='late')

    async def subscribe(self, params: lexicons.KindParams, ctx: Context[None]) -> t.AsyncIterator[lexicons.Event]:
        try:
            _fail_subscription(params)
            for seq in range(params.count):
                yield lexicons.Event(seq=seq, text='x' * 10_000 if params.kind == 'big' else None)
            if params.kind == 'open':
                await asyncio.sleep(3600)
        finally:
            self._probe.events.put('closed')

    async def subscribe_json(self, ctx: Context[str]) -> t.AsyncIterator[lexicons.Notice]:
        yield lexicons.Notice(seq=1)


def _fail_subscription(params: lexicons.KindParams) -> None:
    if params.kind == 'future':
        raise InvalidRequestError('Cursor in the future', error='FutureCursor')
    if params.kind == 'crash':
        raise RuntimeError(SECRET)
