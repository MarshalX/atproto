import pytest
from atproto_lexicon.string_formats import STRING_FORMATS

from tests.interop_test_files import get_test_cases

_FILE_PREFIXES = {
    'at-identifier': 'atidentifier',
    'at-uri': 'aturi',
    'cid': 'cid',
    'datetime': 'datetime',
    'did': 'did',
    'handle': 'handle',
    'language': 'language',
    'nsid': 'nsid',
    'record-key': 'recordkey',
    'space-ref': 'spaceref',
    'tid': 'tid',
}
_VALID = [
    (name, value) for name, prefix in _FILE_PREFIXES.items() for value in get_test_cases(f'{prefix}_syntax_valid.txt')
]
_INVALID = [
    (name, value) for name, prefix in _FILE_PREFIXES.items() for value in get_test_cases(f'{prefix}_syntax_invalid.txt')
]


@pytest.mark.parametrize(('name', 'value'), _VALID)
def test_valid_string(name: str, value: str) -> None:
    STRING_FORMATS[name](value)


@pytest.mark.parametrize(('name', 'value'), _INVALID)
def test_invalid_string(name: str, value: str) -> None:
    with pytest.raises(ValueError):
        STRING_FORMATS[name](value)


@pytest.mark.parametrize('value', get_test_cases('datetime_parse_invalid.txt'))
def test_impossible_datetime(value: str) -> None:
    with pytest.raises(ValueError):
        STRING_FORMATS['datetime'](value)


@pytest.mark.parametrize(
    ('name', 'value'),
    [
        ('datetime', '2024-11-24T06:02:00.1+02:00'),
        ('datetime', '2024-11-24T06:02:00.123456789Z'),
        ('datetime', f'2024-11-24T06:02:00.{"1" * 43}Z'),
        ('datetime', '0000-01-01T00:00:00.000Z'),
        ('datetime', '0000-01-01T00:00:00-01:00'),
        ('datetime', '0000-02-29T00:00:00Z'),
        ('datetime', '0001-01-01T00:00:00+01:00'),
        ('datetime', '9999-12-31T23:59:59Z'),
        ('cid', 'bafyreiclp443lavogvhj3d2ob2cxbfuscni2k5jk7bebjzg7khl3esabwq'),
        ('language', 'pt-BR'),
        ('uri', 'https://example.com/path'),
        ('at-uri', 'at:space/did:plc:abc/com.example.group/default/did:plc:xyz/com.example.post/self'),
    ],
)
def test_other_valid_strings(name: str, value: str) -> None:
    STRING_FORMATS[name](value)


@pytest.mark.parametrize(
    ('name', 'value'),
    [
        ('datetime', '2020-W01-1T00:00:00Z'),
        ('datetime', '2024-11-24T24:00:00Z'),
        ('datetime', '2024-11-24T06:02:00+01:60'),
        ('datetime', f'2024-11-24T06:02:00.{"1" * 44}Z'),
        ('datetime', '0000-02-30T00:00:00Z'),
        ('datetime', '1900-02-29T00:00:00Z'),
        ('datetime', '9999-12-31T23:59:00-00:01'),
        ('datetime', '\uff12024-11-24T06:02:00Z'),
        ('cid', 'short'),
        ('cid', 'bafyrei clp443lavogvhj3d2'),
        ('language', '123'),
        ('uri', '/relative/path'),
        ('uri', 'https://[broken'),
        ('did', 'did:web:example.com%3'),
    ],
)
def test_other_invalid_strings(name: str, value: str) -> None:
    with pytest.raises(ValueError):
        STRING_FORMATS[name](value)
