import json
import threading
import typing as t

import pytest
from atproto_client import models
from atproto_server import AsyncXrpcServer, Limits, XrpcServer, _pipeline
from atproto_server._json import parse_json_object
from atproto_server._validation import describe_problems
from atproto_server.exceptions import InvalidRequestError
from pydantic import BaseModel, ValidationError, field_validator

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import call, read_json, returning

JSON: t.Final = {'content-type': 'application/json'}


def _count(value: object) -> int:
    if isinstance(value, dict):
        return 1 + sum(map(_count, value.values()))
    if isinstance(value, list):
        return 1 + sum(map(_count, value))

    return 1


@pytest.mark.parametrize(
    'text',
    [
        '{}',
        '{ }',
        '{"a":1}',
        '{"a":["x"]}',
        '{"a":[],"b":{},"c":[ \n],"d":[[]]}',
        '{"a":[1,2,3],"b":{"c":null,"d":[true,{"e":"f"}]}}',
        '{"a,[{\\"":"b,,[[{{\\\\","c":["\\",",","]}',
    ],
)
def test_every_value_counts(text: str) -> None:
    count = _count(json.loads(text))

    assert parse_json_object(text.encode(), 64, count) == json.loads(text)
    with pytest.raises(InvalidRequestError, match='too many values'):
        parse_json_object(text.encode(), 64, count - 1)


@pytest.mark.parametrize('item', [b'1,', b'{},', b'[],', b'"",', b'[[1]],', b'{"a":1},'])
def test_huge_structure_is_refused_before_it_is_built(item: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_server._json._decoder', None)
    items = (item * 500_000)[:500_000]

    with pytest.raises(InvalidRequestError, match='too many values'):
        parse_json_object(b'{"a":[' + items + b']}', 64, 50_000)


def test_number_of_values_is_a_limit_of_the_server() -> None:
    server = XrpcServer(limits=Limits(json_values=10))
    server.add(lexicons.CREATE, returning({'text': ''}))

    def post(count: int) -> int:
        body = json.dumps({'text': 'a', 'extra': {'b': [1] * count}}).encode()
        return call(server, 'com.example.create', method='POST', body=body, headers=JSON).status

    assert post(6) == 200
    assert post(7) == 400


def _put_preferences(server: t.Any, items: t.List[t.Any]) -> t.Any:
    server.add(models.AppBskyActorPutPreferences, returning(None))
    body = json.dumps({'preferences': items}).encode()
    return call(server, 'app.bsky.actor.putPreferences', method='POST', body=body, headers=JSON)


def test_default_limit_fits_large_preferences() -> None:
    word = {'id': '3kabc', 'value': 'word', 'targets': ['content', 'tag'], 'actorTarget': 'all'}
    muted_words = {'$type': 'app.bsky.actor.defs#mutedWordsPref', 'items': [word] * 5_000}

    assert _put_preferences(XrpcServer(), [muted_words]).status == 200


def test_many_problems_are_only_counted() -> None:
    few = read_json(_put_preferences(XrpcServer(), [{}] * 6))
    many = read_json(_put_preferences(XrpcServer(), [{}] * 1_001))

    assert few['message'].endswith('and 1 more')
    assert many['message'] == 'Invalid body: 1001 problems'


@pytest.mark.parametrize(('size', 'is_in_thread'), [(100, False), (20_000, True)])
def test_large_bodies_are_validated_in_a_thread(size: int, is_in_thread: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    threads: t.List[threading.Thread] = []
    parse_body = _pipeline.parse_body

    def spy(*args: t.Any) -> t.Any:
        threads.append(threading.current_thread())
        return parse_body(*args)

    monkeypatch.setattr(_pipeline, 'parse_body', spy)
    server = AsyncXrpcServer()
    server.add(lexicons.CREATE, returning({'text': ''}))
    body = json.dumps({'text': 'a', 'extra': {'b': 'c' * size}}).encode()

    assert call(server, 'com.example.create', method='POST', body=body, headers=JSON).status == 200
    assert (threads != [threading.current_thread()]) is is_in_thread


@pytest.mark.parametrize('name', ['$type', 'collection'])
def test_message_that_quotes_a_value_is_replaced(name: str) -> None:
    write = {'$type': 'com.atproto.repo.applyWrites#delete', 'collection': 'com.example.note', 'rkey': 'a'}
    body = json.dumps({'repo': 'did:plc:alice', 'writes': [{**write, name: 'secret value'}]}).encode()
    server = XrpcServer()
    server.add(models.ComAtprotoRepoApplyWrites, returning(None))

    response = call(server, 'com.atproto.repo.applyWrites', method='POST', body=body, headers=JSON)

    assert response.status == 400
    assert 'body/writes/0' in read_json(response)['message']
    assert 'secret value' not in read_json(response)['message']


def test_details_of_a_validator_are_dropped() -> None:
    class Model(BaseModel):
        day: str

        @field_validator('day')
        @classmethod
        def check(cls, value: str) -> str:
            raise ValueError(f'Invalid day: {value}')

    with pytest.raises(ValidationError) as error:
        Model(day='secret value')

    assert describe_problems(error.value, 'body') == 'body/day: Invalid day'
