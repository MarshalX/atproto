import asyncio
import json
import logging
import typing as t

import pytest
from atproto_lexicon import _data_model, validator
from atproto_lexicon.exceptions import LexiconCompilationError
from atproto_lexicon.parser import lexicon_parse
from atproto_server import AsyncXrpcServer, XrpcResponse, XrpcServer
from atproto_server.subscriptions import Frame, encode_message
from atproto_subscription.frames import Frame as SubscriptionFrame
from atproto_subscription.frames import MessageFrame

from tests.test_atproto_server.helpers import AnyServer, call, make_request, read_json, returning

_DEFS = lexicon_parse(
    {
        'lexicon': 1,
        'id': 'com.example.defs',
        'defs': {'note': {'type': 'object', 'required': ['text'], 'properties': {'text': {'type': 'string'}}}},
    }
)
_NOTE_BODY: t.Final = {
    'encoding': 'application/json',
    'schema': {'type': 'object', 'properties': {'note': {'type': 'ref', 'ref': 'com.example.defs#note'}}},
}
_LIMIT: t.Final = {
    'type': 'params',
    'required': ['q'],
    'properties': {'q': {'type': 'string'}, 'limit': {'type': 'integer', 'maximum': 100, 'default': 50}},
}
_JSON: t.Final = {'content-type': 'application/json'}


def _method(kind: str, **definition: t.Any) -> t.Any:
    return lexicon_parse({'lexicon': 1, 'id': 'com.example.call', 'defs': {'main': {'type': kind, **definition}}})


@pytest.fixture(params=[XrpcServer, AsyncXrpcServer])
def server(request: pytest.FixtureRequest) -> AnyServer:
    server: AnyServer = request.param(validate_output='raise')
    return server


def _post(server: AnyServer, body: object) -> t.Any:
    return call(server, 'com.example.call', method='POST', body=json.dumps(body).encode(), headers=_JSON)


def _echo(data: t.Any, _: object) -> t.Any:
    return data


def _reverse(data: bytes, _: object) -> bytes:
    return data[::-1]


def _take_context(_: object) -> None: ...


def test_query(server: AnyServer) -> None:
    def handle(params: t.Any, _: t.Any) -> t.Any:
        return {'note': {'text': f'{params}'}}

    server.add_lexicon(_method('query', parameters=_LIMIT, output=_NOTE_BODY), handle, dependencies=[_DEFS])

    response = call(server, 'com.example.call', 'q=a')
    assert read_json(response) == {'note': {'text': "{'limit': 50, 'q': 'a'}"}}
    assert response.headers['content-type'] == 'application/json'

    for query, message in (
        ('', 'Invalid params/q: required'),
        ('q=a&limit=101', 'Invalid params/limit'),
        ('q=a&limit=x', 'Invalid params/limit'),
    ):
        response = call(server, 'com.example.call', query)
        assert response.status == 400
        assert read_json(response)['error'] == 'InvalidRequest'
        assert read_json(response)['message'].startswith(message)


def test_procedure(server: AnyServer) -> None:
    server.add_lexicon(_method('procedure', input=_NOTE_BODY, output=_NOTE_BODY), _echo, dependencies=[_DEFS])

    body = {'note': {'text': 'hi', 'other': {'$link': 'bafyreihxbhvp2imvzbvzwtwsgdavgkowlzjkbyitbgxkcyowpyuwjwzs3a'}}}
    assert read_json(_post(server, body)) == body

    response = _post(server, {'note': {'text': 1}})
    assert (response.status, read_json(response)['message']) == (400, 'Invalid body/note/text: expected a string')
    response = _post(server, {'note': {'text': 'a', 'input': {'$link': 1}}})
    assert response.status == 400
    assert read_json(response)['message'].startswith('Invalid body/note/input')
    assert _post(server, []).status == 400


def test_data_is_checked_once(server: AnyServer, monkeypatch: pytest.MonkeyPatch) -> None:
    checked: t.List[object] = []

    def check_data(value: object) -> int:
        checked.append(value)
        return _data_model.check_data(value)

    monkeypatch.setattr(validator, 'check_data', check_data)
    monkeypatch.setattr('atproto_server._validation.check_data', check_data)
    server.add_lexicon(_method('procedure', input=_NOTE_BODY), returning(None), dependencies=[_DEFS])

    assert _post(server, {'note': {'text': 'a'}}).status == 200
    assert checked == [{'note': {'text': 'a'}}]


def test_wrong_output(caplog: pytest.LogCaptureFixture) -> None:
    lexicon = _method('query', output=_NOTE_BODY)
    statuses = {}
    for mode in ('raise', 'log', 'off'):
        server = XrpcServer(validate_output=t.cast('t.Any', mode))
        server.add_lexicon(lexicon, returning({'note': {}}), dependencies=[_DEFS])
        with caplog.at_level(logging.WARNING):
            caplog.clear()
            statuses[mode] = (call(server, 'com.example.call').status, 'output/note/text: required' in caplog.text)

    assert statuses == {'raise': (500, True), 'log': (200, True), 'off': (200, False)}


def test_raw_bodies(server: AnyServer) -> None:
    body = {'encoding': '*/*'}
    server.add_lexicon(_method('procedure', input=body, output=body), _reverse)

    response = call(server, 'com.example.call', method='POST', body=b'abc', headers={'content-type': 'image/png'})
    assert (response.status, response.body) == (200, b'cba')


def test_subscription_messages() -> None:
    server = AsyncXrpcServer()
    message = {'schema': {'type': 'union', 'refs': ['#event']}}
    document = _method('subscription', parameters=_LIMIT, message=message)
    document.defs['event'] = _DEFS.defs['note']

    server.add_lexicon(document, returning(None))

    assert server.has_subscriptions
    runtime = server.routes['com.example.call'].runtime
    assert runtime is not None
    assert runtime.documents == {'com.example.call': document}
    frame = encode_message({'$type': 'com.example.call#event', 'text': 'a'}, 'com.example.call', 'xrpc.v0.cbor')
    assert isinstance(frame, bytes)
    assert b'#event' in frame


class _Socket:
    """Client that reads everything until the server closes the connection."""

    def __init__(self) -> None:
        self.frames: t.List[Frame] = []
        self.rejection: t.Optional[XrpcResponse] = None

    async def accept(self, subprotocol: t.Optional[str]) -> None: ...

    async def reject(self, response: XrpcResponse) -> None:
        self.rejection = response

    async def send(self, frame: Frame) -> None:
        self.frames.append(frame)

    async def receive(self) -> t.Optional[Frame]:
        await asyncio.sleep(60)
        return None

    async def close(self, code: int, reason: str) -> None: ...


def _subscribe(params: t.Any, _: object) -> t.Iterator[t.Any]:
    for number in range(params['limit']):
        yield {'$type': 'com.example.call#event', 'text': f'{params["q"]}{number}'}


async def _subscribe_async(params: t.Any, ctx: object) -> t.AsyncIterator[t.Any]:
    for message in _subscribe(params, ctx):
        yield message


def test_subscription(server: AnyServer) -> None:
    document = _method('subscription', parameters=_LIMIT, message={'schema': {'type': 'union', 'refs': ['#event']}})
    document.defs['event'] = _DEFS.defs['note']
    server.add_lexicon(document, _subscribe_async if server.is_async else _subscribe)

    def connect(query: str) -> _Socket:
        socket = _Socket()
        asyncio.run(server.connect(make_request('com.example.call', query, is_async=server.is_async), socket))
        return socket

    frames = [SubscriptionFrame.from_bytes(t.cast('bytes', frame)) for frame in connect('q=a&limit=2').frames]
    assert [(frame.type, frame.body) for frame in frames if isinstance(frame, MessageFrame)] == [
        ('#event', {'text': 'a0'}),
        ('#event', {'text': 'a1'}),
    ]
    assert len(frames) == 2

    rejected = connect('q=a&limit=101')
    assert rejected.frames == []
    assert rejected.rejection is not None
    assert rejected.rejection.status == 400


def _count_chunks(stream: t.Any, _: object) -> t.Any:
    return {'note': {'text': f'{[len(chunk) for chunk in stream]}'}}


async def _count_chunks_async(stream: t.Any, _: object) -> t.Any:
    return {'note': {'text': f'{[len(chunk) async for chunk in stream]}'}}


def test_streamed_body(server: AnyServer) -> None:
    document = _method('procedure', input={'encoding': '*/*'}, output=_NOTE_BODY)
    handler = _count_chunks_async if server.is_async else _count_chunks
    server.add_lexicon(document, handler, dependencies=[_DEFS], stream=True)

    response = call(server, 'com.example.call', method='POST', body=b'abc', headers={'content-type': 'image/png'})
    assert read_json(response) == {'note': {'text': '[3]'}}


def test_registration_is_checked(server: AnyServer) -> None:
    query = _method('query', parameters=_LIMIT, output=_NOTE_BODY)

    with pytest.raises(LexiconCompilationError, match=r'com\.example\.defs'):
        server.add_lexicon(query, returning(None))
    with pytest.raises(TypeError, match='not a lexicon of a method'):
        server.add_lexicon(_DEFS, returning(None))
    with pytest.raises(TypeError, match=r'must take \(params, ctx\)'):
        server.add_lexicon(query, _take_context, dependencies=[_DEFS])

    server.add_lexicon(query, returning(None), dependencies=[_DEFS])
    with pytest.raises(ValueError, match='already registered'):
        server.add_lexicon(query, returning(None), dependencies=[_DEFS])
