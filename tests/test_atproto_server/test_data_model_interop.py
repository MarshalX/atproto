import _pydecimal
import decimal
import json
import typing as t

import pytest
from atproto_lexicon._data_model import check_data
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_server import _json
from atproto_server._json import parse_json_object
from atproto_server.exceptions import InvalidRequestError

from tests.interop_test_files import DATA_MODEL_TEST_FILES_DIR


@pytest.fixture(autouse=True, params=[decimal, _pydecimal], ids=['decimal', 'pydecimal'])
def _decimal_module(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_json, 'Decimal', request.param.Decimal)
    monkeypatch.setattr(_json, 'InvalidOperation', request.param.InvalidOperation)


def _read_bodies(filename: str) -> t.List[t.Any]:
    cases = json.loads(DATA_MODEL_TEST_FILES_DIR.joinpath(filename).read_text(encoding='UTF-8'))
    return [pytest.param(json.dumps(case['json']).encode(), id=case['note']) for case in cases]


def _parse(body: bytes) -> t.Dict[str, t.Any]:
    value = parse_json_object(body, max_depth=32, max_values=1_000)
    check_data(value)
    return value


@pytest.mark.parametrize('body', _read_bodies('data-model-valid.json'))
def test_valid_data(body: bytes) -> None:
    _parse(body)


@pytest.mark.parametrize('body', _read_bodies('data-model-invalid.json'))
def test_invalid_data(body: bytes) -> None:
    with pytest.raises((InvalidRequestError, LexiconValidationError)):
        _parse(body)


@pytest.mark.parametrize(
    ('number', 'expected'),
    [
        ('1.0', 1),
        ('-2.0', -2),
        ('1e3', 1000),
        ('-0.0', 0),
        ('0e99999999', 0),
        ('-0.0E+99999999999999999999999', 0),
        ('0e-99999999999999999999999', 0),
        ('9007199254740993.0', 9007199254740993),
        ('9223372036854775807.0', 2**63 - 1),
        ('-9223372036854775808.0', -(2**63)),
    ],
)
def test_whole_number_is_integer(number: str, expected: int) -> None:
    value = _parse(f'{{"a": {number}}}'.encode())['a']

    assert type(value) is int
    assert value == expected


@pytest.mark.parametrize(
    'number',
    [
        '1.5',
        '1e-3',
        '1e-400',
        '0.99999999999999999999',
        '9007199254740992.5',
        '9223372036854775808.0',
        '-9223372036854775809.0',
        '1e300',
        '1e-99999999999999999999999',
    ],
)
def test_other_float_is_refused(number: str) -> None:
    with pytest.raises(LexiconValidationError, match='floats are not allowed'):
        _parse(f'{{"a": {number}}}'.encode())
