"""ASGI application."""

import asyncio
import contextlib
import typing as t
from urllib.parse import quote

import typing_extensions as te

from atproto_server._threads import yield_to_others
from atproto_server.ext._http import (
    AsyncHttpRoutes,
    client_disconnected,
    get_nsid,
    get_raw_request,
    not_found,
    read_nothing,
)
from atproto_server.http import Headers, XrpcRequest, XrpcResponse, close_body_async
from atproto_server.subscriptions import CLOSE_POLICY_VIOLATION, Frame

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.context import Context

Scope = t.MutableMapping[str, t.Any]
Message = t.MutableMapping[str, t.Any]
Receive = t.Callable[[], t.Awaitable[Message]]
Send = t.Callable[[Message], t.Awaitable[None]]
Respond = t.Callable[[XrpcRequest], t.Awaitable[XrpcResponse]]

_MAX_SIZE_AHEAD: t.Final = 1024 * 1024
_WEBSOCKET_RESPONSE_EXTENSION: t.Final = 'websocket.http.response'


class AsgiApp:
    """ASGI application of a server. Create it with :meth:`AsyncXrpcServer.asgi`."""

    def __init__(self, server: 'AsyncXrpcServer[t.Any]', *, prefix: str) -> None:
        self._server = server
        self._prefix = prefix.rstrip('/')
        self._is_started = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] == 'lifespan':
            self._is_started = True
            await self._serve_lifespan(receive, send)
            return

        if not self._is_started:
            await self._server.startup()
            self._is_started = True

        await self.serve(scope, receive, send)

    async def serve(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Serve one request or one WebSocket connection without starting the lifespans."""
        if scope['type'] == 'http':
            await self._serve_http(scope, receive, send)
        elif scope['type'] == 'websocket':
            await serve_xrpc(self._server, get_nsid(get_path(scope), self._prefix), scope, receive, send)

    async def _serve_http(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = get_path(scope)
        if path in self._server.http_routes:
            await serve_http_route(self._server, path, scope, receive, send)
        else:
            await serve_xrpc(self._server, get_nsid(path, self._prefix), scope, receive, send)

    async def _serve_lifespan(self, receive: Receive, send: Send) -> None:
        await receive()
        try:
            await self._server.startup()
        except Exception as e:
            await send({'type': 'lifespan.startup.failed', 'message': str(e)})
            raise
        await send({'type': 'lifespan.startup.complete'})

        await receive()
        try:
            await self._server.shutdown()
        except Exception as e:
            await send({'type': 'lifespan.shutdown.failed', 'message': str(e)})
            raise
        await send({'type': 'lifespan.shutdown.complete'})


async def serve_xrpc(
    server: 'AsyncXrpcServer[t.Any]', nsid: t.Optional[str], scope: Scope, receive: Receive, send: Send
) -> None:
    """Serve one request or one WebSocket connection of a method.

    Args:
        server: Server to call.
        nsid: Called method. :obj:`None` when the path is outside of XRPC.
        scope: Scope of the request.
        receive: ASGI callable.
        send: ASGI callable.
    """
    if scope['type'] == 'websocket':
        socket = AsgiSocket(scope, receive, send)
        if nsid is None:
            await socket.reject(not_found())
        else:
            await server.connect(build_request(scope, nsid), socket)
        return

    if nsid is None:
        await send_response(not_found(scope['method']), send)
        return

    await serve_http(scope, receive, send, nsid, server.handle)


async def serve_http_route(server: AsyncHttpRoutes, path: str, scope: Scope, receive: Receive, send: Send) -> None:
    """Serve one request to one of :attr:`AsyncXrpcServer.http_routes`."""
    await serve_http(scope, receive, send, '', lambda request: server.handle_http_route(path, request))


def get_path(scope: Scope) -> str:
    """Get the unquoted path below the mount point."""
    path: str = scope['path']
    root_path: str = scope.get('root_path', '').rstrip('/')
    if root_path and path.startswith(f'{root_path}/'):
        return path[len(root_path) :]

    return path


def get_scope(ctx: 'Context[t.Any]', kind: te.Literal['http', 'websocket']) -> t.Dict[str, t.Any]:
    """Get the scope of the request that a method serves.

    Raises:
        :class:`TypeError`: The method is served by another framework, or over another protocol.
    """
    scope: t.Dict[str, t.Any] = get_raw_request(ctx, dict)
    if scope['type'] != kind:
        raise TypeError(f'{ctx.method.nsid} is served over {scope["type"]}')

    return scope


def build_request(
    scope: Scope, nsid: str, read_chunk: t.Optional[t.Callable[[], t.Awaitable[bytes]]] = None
) -> XrpcRequest:
    """Create the neutral request from an ASGI scope."""
    headers = Headers((name.decode('latin-1'), value.decode('latin-1')) for name, value in scope['headers'])
    query = scope.get('query_string', b'').decode('latin-1')
    client = scope.get('client')

    return XrpcRequest(
        method=scope.get('method', 'GET'),
        nsid=nsid,
        headers=headers,
        read_chunk=read_chunk or read_nothing,
        query=query,
        url=_get_url(scope, headers, query),
        client=client[0] if client else None,
        raw=scope,
    )


def replay_body(receive: Receive, body: bytes) -> Receive:
    """Get a callable that gives a request body again after the application has read it.

    Args:
        receive: ASGI callable that has no more parts of the body.
        body: Whole body.
    """
    messages: t.List[Message] = [{'type': 'http.request', 'body': body}]

    async def receive_again() -> Message:
        return messages.pop() if messages else await receive()

    return receive_again


def _get_url(scope: Scope, headers: Headers, query: str) -> str:
    host = headers.get('host')
    if host is None:
        name, port = scope.get('server') or ('', None)
        host = f'{name}:{port}' if port else name

    raw_path = scope.get('raw_path')
    path = raw_path.decode('latin-1') if raw_path else quote(scope['path'])
    url = f'{scope.get("scheme", "http")}://{host}{path}'

    return f'{url}?{query}' if query else url


class _RequestBody:
    """Body of one request, read by the server and watched for the end of the connection.

    It is open until its last part, a disconnect or a failure arrives. What was received before is still read then.

    Attributes:
        failure: Exception of the application or its middleware that ended the body, such as a limit of its size.
    """

    failure: t.Optional[Exception] = None

    def __init__(self, scope: Scope, receive: Receive) -> None:
        self._receive = receive
        self._turn = asyncio.Lock()
        self._ahead = bytearray()
        self._is_taken = asyncio.Event()
        self._is_complete = False
        self._is_gone = False
        self._is_expected = _may_have_body(scope)
        self._is_watched = asyncio.Event()
        if not self._is_expected:
            self._is_watched.set()

    async def read_chunk(self) -> bytes:
        if not self._is_expected:
            return b''

        while self._is_open() and not self._ahead:
            async with self._turn:
                if self._is_open() and not self._ahead:
                    await self._receive_part()

            await yield_to_others()

        if not self._ahead and (self._is_gone or self.failure is not None):
            raise client_disconnected() from self.failure

        chunk = bytes(self._ahead)
        self._ahead.clear()
        self._is_taken.set()
        return chunk

    def watch(self) -> None:
        """Look for the end of the connection although nobody has read the whole body, and maybe nobody will."""
        self._is_watched.set()

    async def wait_for_disconnect(self) -> None:
        """Wait until the client disconnects. Middleware that breaks the protocol never ends this.

        The end of the connection comes after the body. While more than 1 MiB of it waits to be read, it is not seen.
        """
        await self._is_watched.wait()
        with contextlib.suppress(Exception):
            while self._is_open():
                async with self._turn:
                    if self._is_open():
                        await self._receive_part()

                await self._wait_for_room()
                await yield_to_others()

            if self._is_gone or (await self._receive())['type'] == 'http.disconnect':
                return

        await asyncio.Event().wait()

    def _is_open(self) -> bool:
        return not self._is_complete and not self._is_gone and self.failure is None

    async def _receive_part(self) -> None:
        try:
            message = await self._receive()
        except Exception as e:
            if not self._is_expected:
                raise
            self.failure = e
            return

        if message['type'] == 'http.disconnect':
            self._is_gone = True
            return
        if self._is_expected:
            self._ahead += message.get('body', b'')
        if not message.get('more_body', False):
            self._is_complete = True
            self._is_watched.set()

    async def _wait_for_room(self) -> None:
        if self._is_open() and len(self._ahead) > _MAX_SIZE_AHEAD:
            self._is_taken.clear()
            await self._is_taken.wait()


def _may_have_body(scope: Scope) -> bool:
    names = {name for name, _ in scope['headers']}
    return scope['method'] not in ('GET', 'HEAD') or not names.isdisjoint((b'content-length', b'transfer-encoding'))


async def serve_http(scope: Scope, receive: Receive, send: Send, nsid: str, respond: Respond) -> None:
    """Answer one HTTP request, and stop when the client disconnects.

    Args:
        scope: Scope of the request.
        receive: ASGI callable.
        send: ASGI callable.
        nsid: Called method.
        respond: Method of the server that answers the request.
    """
    body = _RequestBody(scope, receive)
    request = build_request(scope, nsid, body.read_chunk)

    exchange = asyncio.ensure_future(_exchange(request, body, respond, send))
    disconnect = asyncio.ensure_future(body.wait_for_disconnect())
    try:
        await asyncio.wait({exchange, disconnect}, return_when=asyncio.FIRST_COMPLETED)
        if exchange.done():
            exchange.result()
    finally:
        request.cancelled = not exchange.done()
        exchange.cancel()
        disconnect.cancel()
        await asyncio.gather(exchange, disconnect, return_exceptions=True)


async def _exchange(request: XrpcRequest, body: _RequestBody, respond: Respond, send: Send) -> None:
    response = await respond(request)
    if body.failure is not None:
        await close_body_async(response.body)
        raise body.failure

    async def send_and_watch(message: Message) -> None:
        await send(message)
        if message.get('more_body', False):
            body.watch()

    await send_response(response, send_and_watch)


async def send_response(response: XrpcResponse, send: Send) -> None:
    """Send a response through ASGI."""
    start = {'type': 'http.response.start', 'status': response.status, 'headers': encode_headers(response)}
    if isinstance(response.body, bytes):
        await send(start)
        await send({'type': 'http.response.body', 'body': response.body})
        return

    stream = response.aiter_body()
    try:
        await send(start)
        async for chunk in stream:
            await send({'type': 'http.response.body', 'body': chunk, 'more_body': True})
    finally:
        await stream.close()

    await send({'type': 'http.response.body', 'body': b''})


def encode_headers(response: XrpcResponse) -> t.List[t.Tuple[bytes, bytes]]:
    """Convert headers to the form of ASGI."""
    return [(name.encode('latin-1'), value.encode('latin-1')) for name, value in response.headers.multi_items()]


class AsgiSocket:
    """WebSocket connection of an ASGI server."""

    def __init__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self._receive = receive
        self._send = send
        self._can_send_response = _WEBSOCKET_RESPONSE_EXTENSION in (scope.get('extensions') or {})

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        await self._receive()
        await self._send({'type': 'websocket.accept', 'subprotocol': subprotocol})

    async def reject(self, response: XrpcResponse) -> None:
        await self._receive()
        if not self._can_send_response:
            await self._send({'type': 'websocket.close', 'code': CLOSE_POLICY_VIOLATION})
            return

        body = b''.join([chunk async for chunk in response.aiter_body()])
        await self._send(
            {'type': 'websocket.http.response.start', 'status': response.status, 'headers': encode_headers(response)}
        )
        await self._send({'type': 'websocket.http.response.body', 'body': body})

    async def send(self, frame: Frame) -> None:
        key = 'text' if isinstance(frame, str) else 'bytes'
        await self._send({'type': 'websocket.send', key: frame})

    async def receive(self) -> t.Optional[Frame]:
        message = await self._receive()
        if message['type'] != 'websocket.receive':
            return None

        text: t.Optional[str] = message.get('text')
        data: bytes = message.get('bytes') or b''
        return data if text is None else text

    async def close(self, code: int, reason: str) -> None:
        await self._send({'type': 'websocket.close', 'code': code, 'reason': reason})
