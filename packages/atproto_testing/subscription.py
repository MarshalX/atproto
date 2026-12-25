"""Subscriptions of a server in the same process."""

import asyncio
import typing as t

import httpx
from atproto_client.exceptions import RequestErrorBase
from atproto_client.models.base import ModelBase
from atproto_client.models.common import XrpcError
from atproto_client.models.utils import get_model_as_dict
from atproto_client.request import _handle_response
from atproto_lexicon.method import Subscription, SubscriptionModule
from atproto_server._validation import validate_strictly
from atproto_server.async_server import AsyncXrpcServer
from atproto_server.http import XrpcRequest, XrpcResponse
from atproto_server.routing import get_method
from atproto_server.server import XrpcServer
from atproto_server.subscriptions import Frame
from atproto_subscription.exceptions import SubscriptionError
from atproto_subscription.frames import ErrorFrame
from atproto_subscription.frames import Frame as BinaryFrame
from pydantic import BaseModel
from pydantic_core import from_json

from atproto_testing._server import AnyServer, authorize, copy_server
from atproto_testing.identities import Identity

ParamsT = t.TypeVar('ParamsT')
MessageT = t.TypeVar('MessageT')

_TYPE_FIELD: t.Final = '$type'


@t.overload
def subscribe(
    server: XrpcServer[t.Any],
    module: SubscriptionModule[ParamsT, MessageT],
    params: t.Union[ParamsT, t.Mapping[str, t.Any], None] = None,
    *,
    as_: t.Optional[Identity] = None,
    headers: t.Optional[t.Mapping[str, str]] = None,
) -> t.Generator[MessageT, None, None]: ...


@t.overload
def subscribe(
    server: AsyncXrpcServer[t.Any],
    module: SubscriptionModule[ParamsT, MessageT],
    params: t.Union[ParamsT, t.Mapping[str, t.Any], None] = None,
    *,
    as_: t.Optional[Identity] = None,
    headers: t.Optional[t.Mapping[str, str]] = None,
) -> t.AsyncGenerator[MessageT, None]: ...


def subscribe(
    server: AnyServer,
    module: SubscriptionModule[t.Any, t.Any],
    params: t.Union[object, t.Mapping[str, t.Any], None] = None,
    *,
    as_: t.Optional[Identity] = None,
    headers: t.Optional[t.Mapping[str, str]] = None,
) -> t.Union[t.Generator[t.Any, None, None], t.AsyncGenerator[t.Any, None]]:
    """Iterate over the messages of a subscription without a network.

    The connection opens with the first message and ends with the iterator. To stop an endless subscription, call
    ``close()`` or, for an asynchronous server, ``aclose()``.

    Args:
        server: Server to test. It is not changed.
        module: Lexicon module of the subscription, such as ``models.ComAtprotoLabelSubscribeLabels``.
        params: Parameters of the subscription.
        as_: Account that signs a service token for the subscription. Its DID resolves without a network.
        headers: Headers of the handshake.

    Raises:
        :class:`atproto_client.exceptions.RequestErrorBase`: The handshake is refused.
        :class:`atproto_subscription.exceptions.SubscriptionError`: The server ends the subscription with an error.
        :class:`ValueError`: A message does not match the lexicon.
    """
    method = t.cast('Subscription[t.Any, t.Any]', get_method(module))
    server = copy_server(server, as_)
    credentials = {} if as_ is None else authorize(server, as_, method.nsid)
    request = _create_request(server, method.nsid, params, {**credentials, **(headers or {})})

    messages = _iterate(server, method, request)
    return messages if isinstance(server, AsyncXrpcServer) else _iterate_in_own_loop(messages)


def _create_request(server: AnyServer, nsid: str, params: object, headers: t.Mapping[str, str]) -> XrpcRequest:
    def read_nothing() -> bytes:
        return b''

    async def read_nothing_async() -> bytes:
        return b''

    values: t.Any = get_model_as_dict(params) if isinstance(params, ModelBase) else params
    return XrpcRequest(
        method='GET',
        nsid=nsid,
        headers=headers,
        read_chunk=read_nothing_async if server.is_async else read_nothing,
        query=str(httpx.QueryParams(values)),
    )


def _iterate_in_own_loop(messages: t.AsyncGenerator[t.Any, None]) -> t.Generator[t.Any, None, None]:
    loop = asyncio.new_event_loop()
    try:
        while True:
            try:
                yield loop.run_until_complete(messages.__anext__())
            except StopAsyncIteration:
                return
    finally:
        loop.run_until_complete(messages.aclose())
        loop.run_until_complete(loop.shutdown_default_executor())
        loop.close()


async def _iterate(
    server: AnyServer, method: 'Subscription[t.Any, t.Any]', request: XrpcRequest
) -> t.AsyncGenerator[t.Any, None]:
    socket = _Socket()
    connection = asyncio.ensure_future(server.connect(request, socket))
    connection.add_done_callback(lambda _: socket.finish())
    try:
        while True:
            frame = await socket.frames.get()
            socket.frames.task_done()
            if frame is None:
                break

            yield _decode_frame(method, frame)

        await connection
        if socket.refusal is not None:
            raise _get_refusal(socket.refusal)
    finally:
        socket.is_abandoned.set()
        await asyncio.gather(connection, return_exceptions=True)


class _Socket:
    """Connection that hands messages over one by one."""

    def __init__(self) -> None:
        self.frames: asyncio.Queue[t.Optional[Frame]] = asyncio.Queue()
        self.is_abandoned = asyncio.Event()
        self.refusal: t.Optional[XrpcResponse] = None

    def finish(self) -> None:
        self.frames.put_nowait(None)

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        """Nothing to do: there is no handshake."""

    async def reject(self, response: XrpcResponse) -> None:
        self.refusal = response

    async def send(self, frame: Frame) -> None:
        self.frames.put_nowait(frame)
        await self.frames.join()

    async def receive(self) -> t.Optional[Frame]:
        await self.is_abandoned.wait()
        return None

    async def close(self, code: int, reason: str) -> None:
        """Nothing to do: the end of the call ends the iteration."""


def _get_refusal(response: XrpcResponse) -> Exception:
    """Get the exception that a client raises for the response."""
    body = response.body if isinstance(response.body, bytes) else b''
    try:
        _handle_response(httpx.Response(response.status, headers=response.headers.multi_items(), content=body))
    except RequestErrorBase as e:
        return e

    return SubscriptionError(f'The server answered with {response.status} instead of messages')


def _decode_frame(method: 'Subscription[t.Any, t.Any]', frame: Frame) -> t.Any:
    message_type, body = _decode_text(method, frame) if isinstance(frame, str) else _decode_binary(frame)
    model = method.messages.get(message_type)
    if model is None:
        raise ValueError(f'{method.nsid} has no message {message_type!r}')

    return validate_strictly(model, body) if issubclass(model, BaseModel) else body


def _decode_binary(data: bytes) -> t.Tuple[str, t.Dict[str, t.Any]]:
    frame = BinaryFrame.from_bytes(data)
    if isinstance(frame, ErrorFrame):
        raise SubscriptionError(XrpcError(frame.body.error, frame.body.message))

    return frame.type, frame.body


def _decode_text(method: 'Subscription[t.Any, t.Any]', data: str) -> t.Tuple[str, t.Dict[str, t.Any]]:
    envelope: t.Dict[str, t.Any] = from_json(data)
    if envelope[_TYPE_FIELD] == 'error':
        raise SubscriptionError(XrpcError(envelope['error'], envelope['message']))

    body: t.Dict[str, t.Any] = envelope['payload']
    message_type: str = body.get(_TYPE_FIELD, '')
    prefix = f'{method.nsid}#'
    return message_type[len(method.nsid) :] if message_type.startswith(prefix) else message_type, body
