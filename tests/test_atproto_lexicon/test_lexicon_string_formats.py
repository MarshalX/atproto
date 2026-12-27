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
    'uri': 'uri',
}
_VALID = [
    (name, value) for name, prefix in _FILE_PREFIXES.items() for value in get_test_cases(f'{prefix}_syntax_valid.txt')
]
_INVALID = [
    (name, value) for name, prefix in _FILE_PREFIXES.items() for value in get_test_cases(f'{prefix}_syntax_invalid.txt')
]


def test_every_format_has_interop_files() -> None:
    assert _FILE_PREFIXES.keys() == STRING_FORMATS.keys()


@pytest.mark.parametrize(('name', 'value'), _VALID)
def test_valid_string(name: str, value: str) -> None:
    STRING_FORMATS[name](value)


@pytest.mark.parametrize(('name', 'value'), _INVALID)
def test_invalid_string(name: str, value: str) -> None:
    with pytest.raises(ValueError):
        STRING_FORMATS[name](value)


@pytest.mark.parametrize(
    ('name', 'value'),
    [(name, value) for name in ('datetime', 'language') for value in get_test_cases(f'{name}_parse_invalid.txt')],
)
def test_well_formed_but_invalid_string(name: str, value: str) -> None:
    with pytest.raises(ValueError):
        STRING_FORMATS[name](value)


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
        ('cid', 'mAXESIA=='),
        ('cid', 'b' * 256),
        ('language', 'x-private'),
        ('language', 'i-klingon'),
        ('language', 'i-tao'),
        ('language', 'i-tay'),
        ('language', 'i-tsu'),
        ('language', 'en-GB-oed'),
        ('language', 'zh-aaa-bbb-ccc'),
        ('language', 'en-1-abc'),
        ('did', 'did:web:example.com%3'),
        ('at-uri', 'at://did:web:example.com%3'),
        ('language', 'zh-cmn-Hans-CN'),
        ('uri', f'https://example.com/{"x" * 8172}'),
        ('uri', 'svn+ssh://example.com'),
        ('uri', 'file:///etc/hosts'),
        ('uri', 'a:?'),
        ('at-uri', 'at://did:web:localhost%3A1234/com.example.post/self'),
        ('at-uri', 'at://did:web:example.com:user:bob/com.example.post/self'),
        ('at-uri', 'at://did:plc:under_score'),
        ('at-uri', 'at://example.com/com.2example.post'),
        ('at-uri', 'at://example.com/COM.Example.post'),
        ('at-uri', f'at://example.com/com.example.post/{"x" * 512}'),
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
        ('cid', 'b' * 257),
        ('language', 'i'),
        ('language', 'x'),
        ('language', 'en--US'),
        ('language', 'en-US-'),
        ('language', 'en-toolongsubtag'),
        ('uri', '/relative/path'),
        ('uri', 'https://'),
        ('uri', 'a:\x00'),
        ('uri', 'a:\x7f'),
        ('uri', 'a:\x80'),
        ('uri', f'https://example.com/{"x" * 8173}'),
        ('at-uri', 'at://example.com/example.post'),
        ('at-uri', 'at://example.com/com.example.my-post'),
        ('at-uri', 'at://example.com/com.example-.post'),
        ('at-uri', f'at://example.com/com.{"x" * 64}.post'),
        ('at-uri', f'at://example.com/com.{"x." * 160}post'),
        ('at-uri', f'at://example.com/com.example.post/{"x" * 513}'),
        ('at-uri', 'at://example.com/com.example.post/..'),
        ('at-uri', f'at://{"x." * 126}com'),
        ('at-uri', f'at://did:plc:{"x" * 2041}'),
    ],
)
def test_other_invalid_strings(name: str, value: str) -> None:
    with pytest.raises(ValueError):
        STRING_FORMATS[name](value)
