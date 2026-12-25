import typing as t

import pytest
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_lexicon.params import ParamType, parse_query

_TYPES = {
    'flag': ParamType('boolean'),
    'limit': ParamType('integer'),
    'q': ParamType('string'),
    'tags': ParamType('string', is_array=True),
    'ids': ParamType('integer', is_array=True),
}


@pytest.mark.parametrize(
    ('query', 'expected'),
    [
        ('', {}),
        ('flag=true', {'flag': True}),
        ('flag=false', {'flag': False}),
        ('limit=50', {'limit': 50}),
        ('limit=-7', {'limit': -7}),
        ('limit=9223372036854775807', {'limit': 2**63 - 1}),
        ('q=a+b%26c', {'q': 'a b&c'}),
        ('q=42', {'q': '42'}),
        ('q=%D0%9F', {'q': 'П'}),
        ('tags=a', {'tags': ['a']}),
        ('tags=a&q=x&tags=b', {'tags': ['a', 'b'], 'q': 'x'}),
        ('ids=1&ids=2', {'ids': [1, 2]}),
        ('q=&limit=&tags=', {}),
        ('other=1&other=2', {}),
    ],
)
def test_parse_query(query: str, expected: t.Dict[str, t.Any]) -> None:
    assert parse_query(query, _TYPES) == expected


@pytest.mark.parametrize(
    ('query', 'message'),
    [
        ('flag=True', 'params/flag: expected true or false'),
        ('flag=1', 'params/flag: expected true or false'),
        ('limit=ten', 'params/limit: expected an integer'),
        ('limit=1.0', 'params/limit: expected an integer'),
        ('limit=%2B1', 'params/limit: expected an integer'),
        ('limit=1_000', 'params/limit: expected an integer'),
        ('limit=+1', 'params/limit: expected an integer'),
        ('limit=%D9%A1', 'params/limit: expected an integer'),
        ('limit=1%0A', 'params/limit: expected an integer'),
        (f'limit={"9" * 5000}', 'params/limit: expected an integer'),
        ('limit=9223372036854775808', 'params/limit: integer does not fit in 64 bits'),
        ('limit=1&limit=2', 'params/limit: must not be repeated'),
        ('flag=false&flag=false', 'params/flag: must not be repeated'),
        ('ids=1&ids=x', 'params/ids: expected an integer'),
        ('q=%FF', 'params: query string is not valid UTF-8'),
        ('q=%', 'params: query string is not percent-encoded correctly'),
        ('q=%2', 'params: query string is not percent-encoded correctly'),
        ('q=é', 'params: query string is not percent-encoded correctly'),
    ],
)
def test_parse_query_rejects(query: str, message: str) -> None:
    with pytest.raises(LexiconValidationError) as error:
        parse_query(query, _TYPES)

    assert str(error.value) == message
