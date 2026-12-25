"""Wire format of AT Protocol XRPC subscriptions: DAG-CBOR framed messages."""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Generic, Optional, Union

import typing_extensions as te
from atproto_core.cbor import decode_dag_multi
from atproto_core.exceptions import AtProtocolError

from atproto_subscription.exceptions import FrameDecodingError

__all__ = [
    'ErrorFrame',
    'ErrorFrameBody',
    'ErrorFrameHeader',
    'Frame',
    'FrameHeader',
    'FrameType',
    'MessageFrame',
    'MessageFrameHeader',
    'parse_frame',
    'parse_frame_header',
]


class FrameType(Enum):
    """Type of frame."""

    MESSAGE = 1
    ERROR = -1

    @classmethod
    def has_value(cls, value: int) -> bool:
        return value in cls._value2member_map_


@dataclass
class MessageFrameHeader:
    """Header of the message frame."""

    op: FrameType = FrameType.MESSAGE  #: Operation. For Message header is :obj:`FrameType.MESSAGE` always.
    t: Optional[str] = None  #: Type of body content.


@dataclass
class ErrorFrameHeader:
    """Header of the error frame."""

    op: FrameType = FrameType.ERROR  #: Operation. For Error header is :obj:`FrameType.ERROR` always.


#: Base frame header.
FrameHeader = Union[MessageFrameHeader, ErrorFrameHeader]


@dataclass
class ErrorFrameBody:
    """Body of error frame."""

    error: str  #: Code of the error.
    message: Optional[str] = None  #: Description of the error.


#: Avoids an `Enum` call per frame.
_FRAME_TYPE_BY_OP: dict[int, FrameType] = {frame_type.value: frame_type for frame_type in FrameType}


def parse_frame_header(raw_header: dict[str, Any]) -> FrameHeader:
    try:
        frame_type = _FRAME_TYPE_BY_OP.get(raw_header['op'])
        if frame_type is None:
            raise FrameDecodingError('Invalid frame type')

        if frame_type is FrameType.ERROR:
            return ErrorFrameHeader(op=frame_type)

        message_type = raw_header.get('t')
        if message_type is not None and not isinstance(message_type, str):
            raise FrameDecodingError('Invalid message type')

        return MessageFrameHeader(op=frame_type, t=message_type)
    except (KeyError, TypeError, AtProtocolError) as e:
        raise FrameDecodingError('Invalid frame header') from e


def parse_frame(header: FrameHeader, raw_body: dict[str, Any]) -> Union['ErrorFrame', 'MessageFrame']:
    if not isinstance(raw_body, dict):
        raise FrameDecodingError('Frame body is not a map')
    if isinstance(header, MessageFrameHeader):
        return MessageFrame(header, raw_body)
    if isinstance(header, ErrorFrameHeader):
        return ErrorFrame(header, _parse_error_body(raw_body))

    raise FrameDecodingError('Invalid frame type')


def _parse_error_body(raw_body: dict[str, Any]) -> ErrorFrameBody:
    error, message = raw_body.get('error'), raw_body.get('message')
    if not isinstance(error, str):
        raise FrameDecodingError('Error frame has no name of the error')

    return ErrorFrameBody(error, message if isinstance(message, str) else None)


_HeaderT = te.TypeVar('_HeaderT', bound=FrameHeader, default=FrameHeader)
_BodyT = te.TypeVar('_BodyT', default=Union[ErrorFrameBody, dict[str, Any]])


@dataclass
class Frame(Generic[_HeaderT, _BodyT]):
    """Base subscription frame."""

    header: _HeaderT  #: Header.
    body: _BodyT  #: Body

    @property
    def operation(self) -> FrameType:
        """:obj:`FrameType`: Frame operation (frame type)."""
        return self.header.op

    @property
    def is_message(self) -> bool:
        """:obj:`bool`: Is frame the MessageFrame."""
        return self.operation is FrameType.MESSAGE

    @property
    def is_error(self) -> bool:
        """:obj:`bool`: Is frame the ErrorFrame."""
        return self.operation is FrameType.ERROR

    @staticmethod
    def from_bytes(data: Union[bytes, bytearray]) -> Union['MessageFrame', 'ErrorFrame']:
        """Decode frame from bytes of stream of bytes.

        Args:
            data: Bytes or stream of bytes of frame.

        Returns:
            :obj:`MessageFrame` or :obj:`ErrorFrame`

        Raises:
            :class:`atproto.exceptions.SubscriptionError`: Invalid data frame.
        """
        # libipld rejects bytearray
        decoded_parts = decode_dag_multi(bytes(data))
        if len(decoded_parts) > 2:
            raise FrameDecodingError('Too many CBOR data parts in the frame')
        if not len(decoded_parts):
            raise FrameDecodingError('Invalid frame without CBOR data')

        raw_header = decoded_parts[0]

        raw_body = None
        if len(decoded_parts) > 1:
            raw_body = decoded_parts[1]

        if raw_body is None:
            raise FrameDecodingError('Frame body not found')

        header = parse_frame_header(raw_header)
        return parse_frame(header, raw_body)


@dataclass
class MessageFrame(Frame[MessageFrameHeader, dict[str, Any]]):
    """Subscription message frame."""

    @property
    def type(self) -> str:
        """:obj:`str`: Type of body. Empty if the frame does not declare it."""
        return self.header.t or ''


@dataclass
class ErrorFrame(Frame[ErrorFrameHeader, ErrorFrameBody]):
    """Subscription error frame."""
