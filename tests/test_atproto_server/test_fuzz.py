"""Random input with a fixed seed. Nothing but the documented errors may come out."""

import json
import random
import typing as t

import pytest
from atproto_server import Context, XrpcServer
from atproto_server._json import parse_json_object
from atproto_server.exceptions import InvalidRequestError
from atproto_server.params import ParamsParser
from atproto_server.routing import SUBPROTOCOL_CBOR, SUBPROTOCOL_JSON
from atproto_server.subscriptions import encode_error, encode_message
from atproto_subscription.frames import ErrorFrame, Frame, MessageFrame

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import call

_QUERY_PARTS: t.Final = (
    *(
        'name',
        'pageLimit',
        'flag',
        'tags',
        'numbers',
        'actor',
        'order',
        '=',
        '=',
        '&',
        '&',
        ';',
        '+',
        '%',
        '%00',
        '%zz',
    ),
    *('%ff', '%F0%9F%A6%8B', '%ED%A0%80', '1', '-1', '9' * 30, 'true', 'false', 'did:plc:a', '\x7f', '\u20ac', ' '),
)
_JSON_PARTS: t.Final = (
    *(
        '{',
        '}',
        '[',
        ']',
        ',',
        ':',
        '"',
        '"text"',
        '"a"',
        '\\',
        '\\ud83e',
        '\\udd8b',
        'NaN',
        '-',
        '1',
        '1e999',
        '9' * 25,
    ),
    *('1', 'true', 'null', ' ', '\u20ac', '\x00', '"text":"a"', '{"text":"a"}'),
)


def test_random_query_strings() -> None:
    rng = random.Random(1)  # noqa: S311
    parser = ParamsParser(lexicons.EchoParams)
    accepted = 0

    for index in range(5_000):
        start = 'name=a&' if index % 2 else ''
        query = start + ''.join(rng.choice(_QUERY_PARTS) for _ in range(rng.randrange(12)))
        try:
            params = t.cast('lexicons.EchoParams', parser.parse(query, 1_000))
        except InvalidRequestError as e:
            assert len(str(e)) < 500
            continue

        accepted += 1
        assert 1 <= params.page_limit <= 100
        params.name.encode('utf-8')

    assert accepted > 100


def test_random_json() -> None:
    rng = random.Random(2)  # noqa: S311
    accepted = 0

    for index in range(5_000):
        text = ''.join(rng.choice(_JSON_PARTS) for _ in range(rng.randrange(12)))
        data = (f'{{"a":[{text}]}}' if index % 2 else text).encode()
        if index % 5 == 0 and data:
            position = rng.randrange(len(data))
            data = data[:position] + bytes([rng.randrange(256)]) + data[position + 1 :]

        try:
            value = parse_json_object(data, 5, 1_000)
        except InvalidRequestError:
            continue

        accepted += 1
        assert value == json.loads(data)
        json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')

    assert accepted > 100


@pytest.mark.parametrize('bracket', ['[', '{"a":'])
def test_very_deep_json(bracket: str) -> None:
    with pytest.raises(InvalidRequestError, match='deep'):
        parse_json_object(b'{"a":' + bracket.encode() * 200_000, 64, 1_000_000)
    with pytest.raises(InvalidRequestError):
        parse_json_object(b'{"a":' + bracket.encode() * 200_000, 10**9, 10**9)


def test_random_requests_never_crash_the_server() -> None:
    rng = random.Random(3)  # noqa: S311
    server = XrpcServer()

    @server.query(lexicons.ECHO)
    def echo(params: lexicons.EchoParams, ctx: Context[None]) -> lexicons.EchoResponse:
        return lexicons.EchoResponse(name=params.name, page_limit=params.page_limit)

    @server.procedure(lexicons.CREATE)
    def create(data: lexicons.NoteData, ctx: Context[None]) -> lexicons.NoteResponse:
        return lexicons.NoteResponse(text=data.text)

    nsids = (
        'com.example.echo',
        'com.example.create',
        '_health',
        '',
        '.',
        'com..a',
        'com.example.\u20ac',
        '%',
        'a' * 999,
    )

    for _ in range(2_000):
        response = call(
            server,
            rng.choice(nsids),
            ''.join(rng.choice(_QUERY_PARTS) for _ in range(rng.randrange(6))),
            method=rng.choice(('GET', 'POST', 'HEAD', 'get', '')),
            body=''.join(rng.choice(_JSON_PARTS) for _ in range(rng.randrange(6))).encode(),
            headers={'content-type': rng.choice(('application/json', '', ';', 'a/b', 'application/json;x'))},
        )
        assert response.status < 500 or response.status == 501


def _random_value(rng: random.Random, depth: int = 0) -> t.Any:
    makers: t.List[t.Callable[[], t.Any]] = [
        lambda: rng.randrange(-(2**63), 2**63),
        lambda: ''.join(chr(rng.choice((65, 0, 0x20AC, 0x1F98B, 34, 92))) for _ in range(rng.randrange(5))),
        lambda: rng.random() < 0.5,
        lambda: None,
    ]
    if depth < 3:
        makers.append(lambda: [_random_value(rng, depth + 1) for _ in range(rng.randrange(4))])
        makers.append(lambda: {f'k{index}': _random_value(rng, depth + 1) for index in range(rng.randrange(4))})

    return rng.choice(makers)()


def test_random_messages_survive_both_framings() -> None:
    rng = random.Random(4)  # noqa: S311
    nsid = 'com.example.subscribe'

    for _ in range(1_000):
        body = {f'k{index}': _random_value(rng) for index in range(rng.randrange(5))}
        message = {'$type': f'{nsid}#event', **body}

        frame = Frame.from_bytes(t.cast('bytes', encode_message(message, nsid, SUBPROTOCOL_CBOR)))
        assert isinstance(frame, MessageFrame)
        assert frame.type == '#event'
        assert frame.body == body
        assert json.loads(encode_message(message, nsid, SUBPROTOCOL_JSON)) == {'$type': 'message', 'payload': message}


def test_type_of_another_lexicon_is_sent_in_full() -> None:
    message = {'$type': 'com.example.other#event', 'seq': 1}
    frame = Frame.from_bytes(t.cast('bytes', encode_message(message, 'com.example.subscribe', SUBPROTOCOL_CBOR)))

    assert isinstance(frame, MessageFrame)
    assert frame.type == 'com.example.other#event'


@pytest.mark.parametrize('message', ['', 'text', '\N{BUTTERFLY}"\\'])
def test_error_frames(message: str) -> None:
    error = InvalidRequestError(message, error='FutureCursor')
    frame = Frame.from_bytes(t.cast('bytes', encode_error(error, SUBPROTOCOL_CBOR)))

    assert isinstance(frame, ErrorFrame)
    assert frame.body.error == 'FutureCursor'
    assert json.loads(encode_error(error, SUBPROTOCOL_JSON))['error'] == 'FutureCursor'
