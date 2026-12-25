"""Subscriptions on the ``websockets`` server, for applications whose framework has no WebSocket."""

import asyncio
import contextlib
import functools
import typing as t
from urllib.parse import unquote, urlsplit

from atproto_core._effects import run_in_thread
from atproto_core._timeouts import wait_for
from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.datastructures import Headers as WebsocketHeaders
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Request, Response

from atproto_server.ext._http import get_nsid, not_found
from atproto_server.http import Headers, XrpcRequest, XrpcResponse
from atproto_server.subscriptions import SubscriptionSocket

if t.TYPE_CHECKING:
    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.server import XrpcServer
    from atproto_server.subscriptions import Frame

    AnyServer = t.Union[XrpcServer[t.Any], AsyncXrpcServer[t.Any]]

_HANDSHAKE_TIMEOUT: t.Final = 10.0


async def serve_forever(server: 'AnyServer', host: str, port: int, *, prefix: str = '/xrpc') -> None:
    """Serve subscriptions until cancelled."""
    async with start_server(server, host, port, prefix=prefix) as websocket_server:
        await websocket_server.serve_forever()


@contextlib.asynccontextmanager
async def start_server(
    server: 'AnyServer', host: str, port: int, *, prefix: str = '/xrpc'
) -> t.AsyncGenerator[Server, None]:
    """Run the lifespans of a server and listen for connections."""
    listener = _Listener(server, prefix.rstrip('/'))
    is_blocking = not server.is_async

    if is_blocking:
        await run_in_thread(server.startup)
    else:
        await t.cast('AsyncXrpcServer[t.Any]', server).startup()

    try:
        async with serve(
            listener.serve_connection,
            host,
            port,
            process_request=listener.process_request,
            select_subprotocol=listener.select_subprotocol,
        ) as websocket_server:
            yield websocket_server
    finally:
        if is_blocking:
            await run_in_thread(server.shutdown)
        else:
            await t.cast('AsyncXrpcServer[t.Any]', server).shutdown()


class _Socket(SubscriptionSocket):
    """Lets the server decide about a handshake that the library drives."""

    def __init__(self, connection: ServerConnection) -> None:
        self._connection = connection
        self.subprotocol: t.Optional[str] = None
        self.refusal: t.Optional[XrpcResponse] = None
        self.is_decided = asyncio.Event()
        self.is_open = asyncio.Event()

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        self.subprotocol = subprotocol
        self.is_decided.set()
        await wait_for(self.is_open.wait(), _HANDSHAKE_TIMEOUT)

    async def reject(self, response: XrpcResponse) -> None:
        self.refusal = response
        self.is_decided.set()

    async def send(self, frame: 'Frame') -> None:
        await self._connection.send(frame)

    async def receive(self) -> t.Optional['Frame']:
        try:
            return await self._connection.recv()
        except ConnectionClosed:
            return None

    async def close(self, code: int, reason: str) -> None:
        await self._connection.close(code, reason)


class _Listener:
    def __init__(self, server: 'AnyServer', prefix: str) -> None:
        self._server = server
        self._prefix = prefix
        self._accepted: t.Dict[ServerConnection, t.Tuple[_Socket, asyncio.Task[None]]] = {}

    async def process_request(self, connection: ServerConnection, request: Request) -> t.Optional[Response]:
        url = urlsplit(request.path)
        nsid = get_nsid(unquote(url.path), self._prefix)
        if nsid is None:
            return _to_response(not_found())

        address = connection.remote_address
        headers = Headers(request.headers.raw_items())
        xrpc_request = XrpcRequest(
            method='GET',
            nsid=nsid,
            headers=headers,
            read_chunk=lambda: b'',
            query=url.query,
            url=f'ws://{headers.get("host", "")}{request.path}',
            client=address[0] if address else None,
            raw=connection,
        )

        socket = _Socket(connection)
        call = asyncio.ensure_future(self._server.connect(xrpc_request, socket))
        await _wait_for_decision(socket, call)
        if socket.refusal is not None:
            return _to_response(socket.refusal)

        self._accepted[connection] = (socket, call)
        call.add_done_callback(functools.partial(self._forget, connection))
        return None

    def _forget(self, connection: ServerConnection, call: 'asyncio.Task[None]') -> None:
        self._accepted.pop(connection, None)
        if not call.cancelled():
            # nobody awaits the call of a client that left during the handshake
            call.exception()

    def select_subprotocol(self, connection: ServerConnection, _: t.Sequence[t.Any]) -> t.Any:
        return self._accepted[connection][0].subprotocol

    async def serve_connection(self, connection: ServerConnection) -> None:
        socket, call = self._accepted[connection]
        socket.is_open.set()
        await call


async def _wait_for_decision(socket: _Socket, call: 'asyncio.Task[None]') -> None:
    """Wait until the server accepts or refuses. The call ends when the library gives the handshake up."""
    decision = asyncio.ensure_future(socket.is_decided.wait())
    try:
        await asyncio.wait({call, decision}, return_when=asyncio.FIRST_COMPLETED)
        if call.done():
            call.result()
    except asyncio.CancelledError:
        call.cancel()
        raise
    finally:
        decision.cancel()


def _to_response(response: XrpcResponse) -> Response:
    body = response.body if isinstance(response.body, bytes) else b''
    headers = WebsocketHeaders(response.headers.multi_items())
    return Response(response.status, '', headers, body)
