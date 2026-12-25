"""Subscriptions over WebSocket: framing, choice of a subprotocol and sending."""

import asyncio
import contextlib
import typing as t
from collections import abc, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http import HTTPStatus

from atproto_client.models.data_model import to_data_model, to_data_model_json
from atproto_core._timeouts import wait_for
from atproto_core.cbor import encode_dag
from pydantic_core import to_json

from atproto_server._pipeline import Subscribing, explain_error_flow, open_subscription_flow
from atproto_server._threads import iterate_in_thread, yield_to_others
from atproto_server.exceptions import ConsumerTooSlowError, InvalidRequestError, XrpcServerError
from atproto_server.http import XrpcResponse, close_body_async
from atproto_server.routing import SUBPROTOCOL_CBOR, SUBPROTOCOL_JSON, SUPPORTED_SUBPROTOCOLS, get_subprotocol

if t.TYPE_CHECKING:
    from atproto_lexicon.method import Subscription

    from atproto_server._base import ServerBase
    from atproto_server.http import Headers, XrpcRequest

CLOSE_NORMAL: t.Final = 1000
CLOSE_UNSUPPORTED_DATA: t.Final = 1003
CLOSE_POLICY_VIOLATION: t.Final = 1008
CLOSE_INTERNAL_ERROR: t.Final = 1011

_SUBPROTOCOL_HEADER: t.Final = 'sec-websocket-protocol'
_TYPE_FIELD: t.Final = '$type'
_FAREWELL_TIMEOUT: t.Final = 5.0
_MAX_REASON_LENGTH: t.Final = 100
_TIMEOUT_PARTS: t.Final = 10

_CBOR_ERROR_HEADER: t.Final = encode_dag({'op': -1})

Frame = t.Union[bytes, str]

# the event loop itself keeps only weak references to tasks
_closings: 't.Set[asyncio.Future[None]]' = set()


class SubscriptionSocket(t.Protocol):
    """WebSocket connection of a framework.

    The server calls :meth:`accept` or :meth:`reject` first, and only once. It never sends concurrently.
    Exceptions of :meth:`send` and :meth:`receive` mean that the client is gone.
    """

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        """Finish the handshake."""

    async def reject(self, response: 'XrpcResponse') -> None:
        """Refuse the handshake with an HTTP response, or close with 1008 when the framework has no way to send one."""

    async def send(self, frame: Frame) -> None:
        """Send a binary or a text message and wait until the client can take more."""

    async def receive(self) -> t.Optional[Frame]:
        """Wait for a message. :obj:`None` means that the client is gone."""

    async def close(self, code: int, reason: str) -> None:
        """Close the connection."""


def negotiate_subprotocol(headers: 'Headers', default: str) -> t.Tuple[str, t.Optional[str]]:
    """Choose the framing.

    Returns:
        :obj:`tuple`: The framing to use and the subprotocol to confirm, if the client offered a known one.
    """
    offered = [item.strip() for value in headers.get_all(_SUBPROTOCOL_HEADER) for item in value.split(',')]
    for subprotocol in offered:
        if subprotocol in SUPPORTED_SUBPROTOCOLS:
            return subprotocol, subprotocol

    return default, None


def encode_message(message: t.Any, nsid: str, subprotocol: str) -> Frame:
    """Encode a message of a subscription."""
    if subprotocol == SUBPROTOCOL_JSON:
        return f'{{"$type":"message","payload":{to_data_model_json(message)}}}'

    body = to_data_model(message)
    message_type = body.pop(_TYPE_FIELD, None)
    if message_type is None:
        return encode_dag({'op': 1}) + encode_dag(body)

    return encode_dag({'op': 1, 't': _shorten_type(message_type, nsid)}) + encode_dag(body)


def _shorten_type(message_type: str, nsid: str) -> str:
    """Leave only the fragment of a type from the lexicon of the subscription."""
    return message_type[len(nsid) :] if message_type.startswith(f'{nsid}#') else message_type


def encode_error(error: XrpcServerError, subprotocol: str) -> Frame:
    """Encode the last message of a subscription that failed."""
    body = {'error': error.error, 'message': error.public_message}
    if subprotocol == SUBPROTOCOL_CBOR:
        return _CBOR_ERROR_HEADER + encode_dag(body)

    return to_json({_TYPE_FIELD: 'error', **body}).decode()


async def serve_subscription(server: 'ServerBase', request: 'XrpcRequest', socket: SubscriptionSocket) -> None:
    """Serve one connection until either side ends it."""
    opened = await _open(server, request)
    if isinstance(opened, XrpcResponse):
        try:
            await socket.reject(opened)
        finally:
            await close_body_async(opened.body)
        return

    method = t.cast('Subscription[t.Any, t.Any]', opened.ctx.method)
    subprotocol, confirmed = negotiate_subprotocol(request.headers, get_subprotocol(method))
    try:
        await socket.accept(confirmed)
        await _Connection(server, socket, opened, subprotocol).run()
    finally:
        await close_body_async(opened.messages)


async def _open(server: 'ServerBase', request: 'XrpcRequest') -> t.Union[XrpcResponse, Subscribing]:
    opening = asyncio.ensure_future(server.run_in_loop(open_subscription_flow(server, request)))
    try:
        return await asyncio.shield(opening)
    except asyncio.CancelledError:
        request.cancelled = True
        opening.add_done_callback(_close_late)
        # a thread cannot be interrupted, and its result would be lost
        if server.is_async:
            await _cancel(opening)
        raise


def _close_late(opening: 'asyncio.Future[t.Union[XrpcResponse, Subscribing]]') -> None:
    if opening.cancelled() or opening.exception() is not None:
        return

    opened = opening.result()
    closing = asyncio.ensure_future(
        close_body_async(opened.body if isinstance(opened, XrpcResponse) else opened.messages)
    )
    _closings.add(closing)
    closing.add_done_callback(_closings.discard)


class _FrameBuffer:
    """Queue of frames bounded in bytes. A frame takes its place until it is sent."""

    def __init__(self, max_size: int) -> None:
        self._max_size = max_size
        self._size = 0
        self._frames: t.Deque[t.Tuple[Frame, int]] = deque()
        self._is_finished = False
        self.sent_count = 0
        self._changed = asyncio.Event()

    async def put(self, frame: Frame, timeout: float) -> None:
        size = len(frame.encode('utf-8') if isinstance(frame, str) else frame)
        if not self._has_room(size):
            room = asyncio.ensure_future(self._wait_until(lambda: self._has_room(size)))
            try:
                if not await _wait_in_parts({room}, timeout):
                    raise ConsumerTooSlowError
            finally:
                room.cancel()

        self._size += size
        self._frames.append((frame, size))
        self._changed.set()

    async def drain(self, send: t.Callable[[Frame], t.Awaitable[None]]) -> None:
        """Send frames until the buffer is finished and empty."""
        while True:
            await self._wait_until(lambda: bool(self._frames) or self._is_finished)
            if not self._frames:
                return

            frame, size = self._frames[0]
            await send(frame)

            self._frames.popleft()
            self.sent_count += 1
            self._size -= size
            self._changed.set()
            await yield_to_others()

    def finish(self, frame: t.Optional[Frame]) -> None:
        """Add the last frame past the limit."""
        if frame is not None:
            self._frames.append((frame, 0))

        self._is_finished = True
        self._changed.set()

    def _has_room(self, size: int) -> bool:
        return not self._size or self._size + size <= self._max_size

    async def _wait_until(self, is_ready: t.Callable[[], bool]) -> None:
        while not is_ready():
            self._changed.clear()
            await self._changed.wait()


@dataclass
class _Ending:
    """How a connection ends.

    Attributes:
        code: Close code of WebSocket.
        error: Error to send before closing.
        is_urgent: Whether to drop the messages that wait to be sent.
    """

    code: int = CLOSE_NORMAL
    error: t.Optional[XrpcServerError] = None
    is_urgent: bool = False


class _Connection:
    def __init__(self, server: 'ServerBase', socket: SubscriptionSocket, opened: Subscribing, subprotocol: str) -> None:
        self._server = server
        self._socket = socket
        self._ctx = opened.ctx
        self._messages = opened.messages
        self._limits = opened.limits
        self._subprotocol = subprotocol
        self._buffer = _FrameBuffer(opened.limits.stream_buffer)
        self._is_failure_reported = False

    async def run(self) -> None:
        producer = asyncio.ensure_future(self._produce())
        sender = asyncio.ensure_future(self._buffer.drain(self._socket.send))
        reader = asyncio.ensure_future(self._socket.receive())

        try:
            await asyncio.wait({producer, sender, reader}, return_when=asyncio.FIRST_COMPLETED)
            ending = await self._get_ending(producer, sender, reader)
            if ending is not None:
                await self._end(ending, sender, reader)
        finally:
            self._ctx.request.cancelled = True
            await _cancel(producer, sender, reader)
            await self._report_late_failure(producer)

    async def _report_late_failure(self, producer: 'asyncio.Future[None]') -> None:
        failure = None if producer.cancelled() or self._is_failure_reported else producer.exception()
        if isinstance(failure, Exception):
            await self._explain(failure)

    async def _explain(self, failure: Exception) -> XrpcServerError:
        self._is_failure_reported = True
        return await self._server.run_in_loop(explain_error_flow(self._server, self._ctx, failure))

    async def _produce(self) -> None:
        if isinstance(self._messages, abc.AsyncIterable):
            await self._produce_from(self._messages.__aiter__())
            return

        # every subscriber blocks its own thread, so the shared executor would run out of them
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            await self._produce_from(iterate_in_thread(self._messages, executor))
        finally:
            executor.shutdown(wait=False)

    async def _produce_from(self, messages: t.AsyncIterator[t.Any]) -> None:
        try:
            async for message in messages:
                frame = encode_message(message, self._ctx.method.nsid, self._subprotocol)
                await self._buffer.put(frame, self._limits.stream_timeout)
                await yield_to_others()
        finally:
            close = getattr(messages, 'aclose', None)
            if close is not None:
                await close()

    async def _get_ending(
        self,
        producer: 'asyncio.Future[None]',
        sender: 'asyncio.Future[None]',
        reader: 'asyncio.Future[t.Optional[Frame]]',
    ) -> t.Optional[_Ending]:
        """Decide how to end the connection. :obj:`None` means that the client is gone."""
        if reader.done():
            return _refuse_message(reader)
        if sender.done():
            return None

        failure = producer.exception()
        if failure is None:
            return _Ending()
        if not isinstance(failure, Exception):
            raise failure

        error = await self._explain(failure)
        code = CLOSE_INTERNAL_ERROR if error.status >= HTTPStatus.INTERNAL_SERVER_ERROR else CLOSE_POLICY_VIOLATION
        return _Ending(code, error, is_urgent=isinstance(failure, ConsumerTooSlowError))

    async def _end(
        self, ending: _Ending, sender: 'asyncio.Future[None]', reader: 'asyncio.Future[t.Optional[Frame]]'
    ) -> None:
        if ending.is_urgent:
            await _cancel(sender)
            await self._end_now(ending)
            return

        self._buffer.finish(self._encode_error(ending))
        if await self._wait_until_sent(sender, reader):
            await self._close(ending)
            return

        slowness = _Ending(CLOSE_POLICY_VIOLATION, ConsumerTooSlowError(), is_urgent=True)
        interruption = _refuse_message(reader) if reader.done() else slowness
        if interruption is not None:
            await _cancel(sender)
            await self._end_now(interruption)

    async def _end_now(self, ending: _Ending) -> None:
        frame = self._encode_error(ending)
        if frame is not None:
            sender = asyncio.ensure_future(self._socket.send(frame))
            await _wait_in_parts({sender}, _FAREWELL_TIMEOUT)
            await _cancel(sender)

        await self._close(ending)

    async def _close(self, ending: _Ending) -> None:
        reason = ending.error.error if ending.error else ''
        with contextlib.suppress(Exception):
            await wait_for(self._socket.close(ending.code, reason[:_MAX_REASON_LENGTH]), _FAREWELL_TIMEOUT)

    def _encode_error(self, ending: _Ending) -> t.Optional[Frame]:
        return None if ending.error is None else encode_error(ending.error, self._subprotocol)

    async def _wait_until_sent(
        self, sender: 'asyncio.Future[None]', reader: 'asyncio.Future[t.Optional[Frame]]'
    ) -> bool:
        """Wait for the end of the buffer as long as the client takes frames and is silent."""
        sent_count = -1
        while not sender.done() and not reader.done() and sent_count != self._buffer.sent_count:
            sent_count = self._buffer.sent_count
            await _wait_in_parts({sender, reader}, self._limits.stream_timeout)

        return sender.done()


def _refuse_message(reader: 'asyncio.Future[t.Optional[Frame]]') -> t.Optional[_Ending]:
    """Refuse what the client has sent. :obj:`None` means that it is gone."""
    if reader.exception() is not None or reader.result() is None:
        return None

    refusal = InvalidRequestError('XRPC subscriptions do not accept messages')
    return _Ending(CLOSE_UNSUPPORTED_DATA, refusal, is_urgent=True)


async def _wait_in_parts(futures: 't.Set[asyncio.Future[t.Any]]', timeout: float) -> 't.Set[asyncio.Future[t.Any]]':
    """Wait for the first of futures. The result is empty when the time is over.

    A pause of the whole event loop ends only one part of the time, so a consumer does not pay for a busy server.
    """
    for _ in range(_TIMEOUT_PARTS):
        done, _pending = await asyncio.wait(
            futures, timeout=timeout / _TIMEOUT_PARTS, return_when=asyncio.FIRST_COMPLETED
        )
        if done:
            return done

    return set()


async def _cancel(*futures: 'asyncio.Future[t.Any]') -> None:
    for future in futures:
        future.cancel()

    await asyncio.gather(*futures, return_exceptions=True)
