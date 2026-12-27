import json
import time
import typing as t

import pytest
from atproto_subscription.frames import ErrorFrame, Frame, MessageFrame
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import ClientConnection
from websockets.sync.connection import Connection
from websockets.typing import Subprotocol

from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.conftest import RunningApp
from tests.test_atproto_server.conformance.harness import Feature, Harness, needs
from tests.test_atproto_server.websocket_client import connect

CBOR: t.Final = 'xrpc.v0.cbor'
JSON: t.Final = 'xrpc.v1.json'


def _open(app: RunningApp, path: str, *subprotocols: str, **kwargs: t.Any) -> ClientConnection:
    url = f'{app.url}{app.mount}/xrpc/{path}'.replace('http', 'ws', 1)
    offered = [Subprotocol(subprotocol) for subprotocol in subprotocols] or None
    return connect(url, subprotocols=offered, open_timeout=None, close_timeout=1, **kwargs)


def _read_all(connection: Connection) -> t.Tuple[t.List[t.Union[str, bytes]], t.Optional[int]]:
    frames = []
    try:
        while True:
            frames.append(connection.recv())
    except ConnectionClosed:
        return frames, connection.close_code


@needs(Feature.WEBSOCKET)
def test_messages(app: RunningApp) -> None:
    with _open(app, 'com.example.subscribe?kind=count') as connection:
        frames, code = _read_all(connection)

    decoded = [Frame.from_bytes(t.cast('bytes', frame)) for frame in frames]
    assert all(isinstance(frame, MessageFrame) and frame.type == '#event' for frame in decoded)
    assert [frame.body for frame in decoded] == [{'seq': 0}, {'seq': 1}, {'seq': 2}]
    assert code == 1000
    assert connection.subprotocol is None


@needs(Feature.WEBSOCKET)
@pytest.mark.parametrize(
    ('offered', 'confirmed'),
    [((CBOR,), CBOR), ((JSON,), JSON), ((JSON, CBOR), JSON), (('unknown', CBOR, JSON), CBOR), (('unknown',), None)],
)
def test_subprotocol_is_negotiated(app: RunningApp, offered: t.Tuple[str, ...], confirmed: t.Optional[str]) -> None:
    with _open(app, 'com.example.subscribe?kind=count&count=1', *offered) as connection:
        (frame,), _ = _read_all(connection)

    assert connection.subprotocol == confirmed
    assert isinstance(frame, str if confirmed == JSON else bytes)


@needs(Feature.WEBSOCKET)
def test_subprotocol_of_the_lexicon_is_the_default(app: RunningApp) -> None:
    headers = {'authorization': f'Bearer {application.TOKEN}'}
    with _open(app, 'com.example.subscribeJson', additional_headers=headers) as connection:
        (frame,), code = _read_all(connection)

    assert json.loads(frame) == {'$type': 'message', 'payload': {'$type': 'com.example.subscribeJson#notice', 'seq': 1}}
    assert connection.subprotocol is None
    assert code == 1000


@needs(Feature.WEBSOCKET)
@pytest.mark.parametrize(
    ('kind', 'error', 'message', 'code'),
    [
        ('future', 'FutureCursor', 'Cursor in the future', 1008),
        ('crash', 'InternalServerError', 'Internal Server Error', 1011),
    ],
)
def test_error_frame(app: RunningApp, kind: str, error: str, message: str, code: int) -> None:
    with _open(app, f'com.example.subscribe?kind={kind}') as connection:
        (raw_frame,), close_code = _read_all(connection)

    frame = Frame.from_bytes(t.cast('bytes', raw_frame))
    assert isinstance(frame, ErrorFrame)
    assert (frame.body.error, frame.body.message) == (error, message)
    assert close_code == code
    assert len(app.probe.errors) == (1 if code == 1011 else 0)


@needs(Feature.WEBSOCKET)
def test_error_frame_in_json(app: RunningApp) -> None:
    with _open(app, 'com.example.subscribe?kind=future', JSON) as connection:
        (frame,), _ = _read_all(connection)

    assert json.loads(frame) == {'$type': 'error', 'error': 'FutureCursor', 'message': 'Cursor in the future'}


@needs(Feature.WEBSOCKET)
@pytest.mark.parametrize('message', ['text', b'bytes'])
def test_message_of_the_client_closes_the_connection(app: RunningApp, message: t.Union[str, bytes]) -> None:
    with _open(app, 'com.example.subscribe?kind=open&count=1') as connection:
        connection.recv()
        connection.send(message)
        (raw_frame,), code = _read_all(connection)

    frame = Frame.from_bytes(t.cast('bytes', raw_frame))
    assert isinstance(frame, ErrorFrame)
    assert frame.body.error == 'InvalidRequest'
    assert code == 1003
    app.probe.wait_for('closed')


@needs(Feature.WEBSOCKET)
def test_disconnect_closes_the_handler(app: RunningApp) -> None:
    with _open(app, 'com.example.subscribe?kind=open&count=1') as connection:
        connection.recv()

    app.probe.wait_for('closed')
    assert app.probe.errors == []


@needs(Feature.WEBSOCKET)
def test_slow_consumer_is_dropped(harness: Harness) -> None:
    for module in harness.requires:
        pytest.importorskip(module)

    probe = application.Probe('')
    server = application.build_server(probe, is_async=harness.is_async, stream_timeout=0.5)
    with harness.serve(server, '') as url:
        socket_url = f'{url}/xrpc/com.example.subscribe?kind=big&count=100000'.replace('http', 'ws', 1)
        with connect(socket_url, open_timeout=None, close_timeout=1, max_queue=1, compression=None) as connection:
            probe.wait_for('closed')
            frames, _ = _read_all(connection)

    assert len(frames) < 100_000
    assert probe.errors == []


@needs(Feature.WEBSOCKET)
def test_consumer_that_pauses_gets_everything(harness: Harness) -> None:
    for module in harness.requires:
        pytest.importorskip(module)

    server = application.build_server(application.Probe(''), is_async=harness.is_async)
    with harness.serve(server, '') as url:
        socket_url = f'{url}/xrpc/com.example.subscribe?kind=big&count=1000'.replace('http', 'ws', 1)
        with connect(socket_url, open_timeout=None, close_timeout=1, compression=None) as connection:
            first = connection.recv()
            time.sleep(0.1)
            frames, code = _read_all(connection)

    bodies = [Frame.from_bytes(t.cast('bytes', frame)).body for frame in (first, *frames)]
    assert bodies == [{'seq': seq, 'text': 'x' * 10_000} for seq in range(1_000)]
    assert code == 1000


@needs(Feature.WEBSOCKET)
@pytest.mark.parametrize('path', ['com.example.subscribe', 'com.example.subscribeJson', 'com.example.unknown', 'x'])
def test_handshake_is_refused(app: RunningApp, path: str) -> None:
    with pytest.raises((InvalidStatus, ConnectionClosed)), _open(app, path) as connection:
        connection.recv()


@needs(Feature.WEBSOCKET, Feature.WEBSOCKET_REFUSAL)
@pytest.mark.parametrize(
    ('path', 'status', 'error'),
    [
        ('com.example.subscribe', 400, 'InvalidRequest'),
        ('com.example.subscribeJson', 401, 'AuthenticationRequired'),
        ('com.example.unknown', 501, 'MethodNotImplemented'),
        ('com.example.ping', 400, 'InvalidRequest'),
    ],
)
def test_refusal_is_an_http_error(app: RunningApp, path: str, status: int, error: str) -> None:
    with pytest.raises(InvalidStatus) as refusal, _open(app, path):
        pass

    response = refusal.value.response
    assert response.status_code == status
    assert json.loads(response.body or b'')['error'] == error
