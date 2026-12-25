"""Framing of decoded Firehose frames."""

import typing as t

import libipld
import pytest
from atproto_core.cid import CID
from atproto_subscription.exceptions import FrameDecodingError
from atproto_subscription.frames import (
    ErrorFrame,
    ErrorFrameBody,
    ErrorFrameHeader,
    Frame,
    FrameType,
    MessageFrame,
    MessageFrameHeader,
    parse_frame_header,
)

from .conftest import ERROR_FRAME_WITH_ISSUES, error_frame, message_frame


def test_message_frame_header() -> None:
    frame = Frame.from_bytes(message_frame(seq=1))

    assert isinstance(frame, MessageFrame)
    assert isinstance(frame.header, MessageFrameHeader)
    assert frame.header.op is FrameType.MESSAGE
    assert frame.operation is FrameType.MESSAGE
    assert frame.is_message
    assert not frame.is_error
    assert frame.type == '#commit'


def test_error_frame_header() -> None:
    frame = Frame.from_bytes(error_frame('ConsumerTooSlow', 'stream consumer too slow'))

    assert isinstance(frame, ErrorFrame)
    assert isinstance(frame.header, ErrorFrameHeader)
    assert frame.header.op is FrameType.ERROR
    assert frame.operation is FrameType.ERROR
    assert frame.is_error
    assert not frame.is_message
    assert frame.body.error == 'ConsumerTooSlow'
    assert frame.body.message == 'stream consumer too slow'


def test_unknown_operation_is_rejected() -> None:
    raw = libipld.encode_dag_cbor({'op': 42}) + libipld.encode_dag_cbor({})

    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(raw)


def test_bytearray_is_accepted() -> None:
    frame = Frame.from_bytes(bytearray(message_frame(seq=1)))

    assert isinstance(frame, MessageFrame)
    assert frame.body['seq'] == 1


def test_links_are_decoded_to_cids() -> None:
    cid = CID('bafyreie5737gdxlw5i64vzichcalba3z2v5n6icifvx5xytvske7mr3hpm')
    raw = libipld.encode_dag_cbor({'op': 1, 't': '#commit'}) + libipld.encode_dag_cbor(
        {'commit': cid, 'blocks': b'\x00\x01'}
    )
    frame = Frame.from_bytes(raw)

    assert isinstance(frame, MessageFrame)
    assert isinstance(frame.body['commit'], CID)
    assert frame.body['commit'] == cid
    assert frame.body['blocks'] == b'\x00\x01'


def test_message_frame_without_type() -> None:
    raw = libipld.encode_dag_cbor({'op': 1}) + libipld.encode_dag_cbor({})
    frame = Frame.from_bytes(raw)

    assert isinstance(frame, MessageFrame)
    assert frame.type == ''


def _frame(header: t.Any, body: t.Any) -> bytes:
    return libipld.encode_dag_cbor(header) + libipld.encode_dag_cbor(body)


def test_error_frame_with_unknown_fields() -> None:
    frame = Frame.from_bytes(ERROR_FRAME_WITH_ISSUES)

    assert frame == ErrorFrame(ErrorFrameHeader(), ErrorFrameBody('InvalidRequest', 'x'))


@pytest.mark.parametrize('body', [{'error': 'FutureCursor'}, {'error': 'FutureCursor', 'message': ['x']}])
def test_error_frame_without_readable_message(body: t.Dict[str, t.Any]) -> None:
    frame = Frame.from_bytes(_frame({'op': -1}, body))

    assert frame == ErrorFrame(ErrorFrameHeader(), ErrorFrameBody('FutureCursor'))


@pytest.mark.parametrize('header', [None, [], 'op', 1])
def test_header_that_is_not_a_map_is_rejected(header: t.Any) -> None:
    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(_frame(header, {}))


@pytest.mark.parametrize('operation', [None, [None], {}, 'x', '1', b'', 0, 1.5, 1e300])
def test_malformed_operation_is_rejected(operation: t.Any) -> None:
    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(_frame({'op': operation}, {}))


@pytest.mark.parametrize('operation', [float('inf'), float('nan')])
def test_operation_that_is_not_finite_is_rejected(operation: float) -> None:
    with pytest.raises(FrameDecodingError):
        parse_frame_header({'op': operation})


@pytest.mark.parametrize('message_type', [1, [], {}, b'#commit'])
def test_message_type_that_is_not_a_string_is_rejected(message_type: t.Any) -> None:
    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(_frame({'op': 1, 't': message_type}, {}))


@pytest.mark.parametrize('operation', [1, -1])
@pytest.mark.parametrize('body', [None, [], 'x', 1])
def test_body_that_is_not_a_map_is_rejected(operation: int, body: t.Any) -> None:
    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(_frame({'op': operation}, body))


@pytest.mark.parametrize('body', [{}, {'message': 'x'}, {'error': None}, {'error': 1}])
def test_error_frame_without_error_name_is_rejected(body: t.Dict[str, t.Any]) -> None:
    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(_frame({'op': -1}, body))


def test_header_without_operation_is_rejected() -> None:
    with pytest.raises(FrameDecodingError):
        Frame.from_bytes(_frame({'t': '#commit'}, {}))
