import typing as t
from functools import lru_cache

import pytest
from atproto_client.exceptions import ModelError
from atproto_client.models import string_formats
from atproto_client.models.string_formats import _OPT_IN_KEY
from atproto_client.models.utils import get_or_create
from pydantic import BaseModel, TypeAdapter, ValidationError

from tests.interop_test_files import get_test_cases

if t.TYPE_CHECKING:
    import re


@lru_cache
def read_test_data() -> t.Dict[str, t.Dict[str, t.List[str]]]:
    """Load all test data once at session start"""
    return {
        'valid': {
            'handle': get_test_cases('handle_syntax_valid.txt'),
            'did': get_test_cases('did_syntax_valid.txt'),
            'nsid': get_test_cases('nsid_syntax_valid.txt'),
            'at_uri': get_test_cases('aturi_syntax_valid.txt'),
            'datetime': get_test_cases('datetime_syntax_valid.txt'),
            'tid': get_test_cases('tid_syntax_valid.txt'),
            'record_key': get_test_cases('recordkey_syntax_valid.txt'),
            'space_ref': get_test_cases('spaceref_syntax_valid.txt'),
            'cid': get_test_cases('cid_syntax_valid.txt'),
            'language': get_test_cases('language_syntax_valid.txt'),
            'uri': get_test_cases('uri_syntax_valid.txt'),
        },
        'invalid': {
            'handle': get_test_cases('handle_syntax_invalid.txt'),
            'did': get_test_cases('did_syntax_invalid.txt'),
            'nsid': get_test_cases('nsid_syntax_invalid.txt'),
            'at_uri': get_test_cases('aturi_syntax_invalid.txt'),
            'datetime': get_test_cases('datetime_syntax_invalid.txt'),
            'tid': get_test_cases('tid_syntax_invalid.txt'),
            'record_key': get_test_cases('recordkey_syntax_invalid.txt'),
            'space_ref': get_test_cases('spaceref_syntax_invalid.txt'),
            'cid': get_test_cases('cid_syntax_invalid.txt'),
            'language': get_test_cases('language_syntax_invalid.txt'),
            'uri': get_test_cases('uri_syntax_invalid.txt'),
        },
    }


def _get_short_values(kind: str, field_name: str) -> t.List[str]:
    # the patterns do not limit the total length of a value
    return [value for value in read_test_data()[kind][field_name] if len(value) <= 253]


def _get_type_adapter(field_name: str) -> TypeAdapter[str]:
    field_name_to_adapter: t.Dict[str, TypeAdapter[str]] = {
        'at_uri': TypeAdapter(string_formats.AtUri),
        'datetime': TypeAdapter(string_formats.DateTime),
        'handle': TypeAdapter(string_formats.Handle),
        'did': TypeAdapter(string_formats.Did),
        'nsid': TypeAdapter(string_formats.Nsid),
        'tid': TypeAdapter(string_formats.Tid),
        'record_key': TypeAdapter(string_formats.RecordKey),
        'space_ref': TypeAdapter(string_formats.SpaceRef),
        'cid': TypeAdapter(string_formats.Cid),
        'language': TypeAdapter(string_formats.Language),
        'uri': TypeAdapter(string_formats.Uri),
    }
    return field_name_to_adapter[field_name]


@pytest.fixture
def valid_data() -> t.Dict[str, str]:
    """Get first valid example of each type plus constants"""
    test_data = read_test_data()
    return {
        'handle': test_data['valid']['handle'][0],
        'did': test_data['valid']['did'][0],
        'nsid': test_data['valid']['nsid'][0],
        'at_uri': test_data['valid']['at_uri'][0],
        'cid': test_data['valid']['cid'][0],
        'datetime': test_data['valid']['datetime'][0],
        'tid': test_data['valid']['tid'][0],
        'record_key': test_data['valid']['record_key'][0],
        'uri': test_data['valid']['uri'][0],
        'language': test_data['valid']['language'][0],
    }


@pytest.fixture
def invalid_data() -> t.Dict[str, str]:
    """Get first invalid example of each type plus constants"""
    test_data = read_test_data()
    return {
        'handle': test_data['invalid']['handle'][0],
        'did': test_data['invalid']['did'][0],
        'nsid': test_data['invalid']['nsid'][0],
        'at_uri': test_data['invalid']['at_uri'][0],
        'cid': test_data['invalid']['cid'][0],
        'datetime': test_data['invalid']['datetime'][0],
        'tid': test_data['invalid']['tid'][0],
        'record_key': test_data['invalid']['record_key'][0],
        'uri': test_data['invalid']['uri'][0],
        'language': test_data['invalid']['language'][0],
    }


@pytest.mark.parametrize(
    'field_name,invalid_value',
    [
        (field_name, invalid_value)
        for field_name, invalid_values in read_test_data()['invalid'].items()
        for invalid_value in invalid_values
    ],
)
def test_string_format_validation_with_invalid(field_name: str, invalid_value: str) -> None:
    """Test validation with invalid data for each string format type."""
    SomeTypeAdapter = _get_type_adapter(field_name)

    # Test that validation is skipped by default
    assert SomeTypeAdapter.validate_python(invalid_value) == invalid_value

    # Test that invalid data fails strict validation
    with pytest.raises(ValidationError):
        SomeTypeAdapter.validate_python(invalid_value, context={_OPT_IN_KEY: True})


@pytest.mark.parametrize(
    'field_name,valid_value',
    [
        (field_name, valid_value)
        for field_name, valid_values in read_test_data()['valid'].items()
        for valid_value in valid_values
    ],
)
def test_string_format_validation_with_valid(field_name: str, valid_value: str) -> None:
    """Test validation with valid data for each string format type."""
    SomeTypeAdapter = _get_type_adapter(field_name)

    # Test that validation is skipped by default
    assert SomeTypeAdapter.validate_python(valid_value) == valid_value

    # Test that valid data passes strict validation
    validated = SomeTypeAdapter.validate_python(valid_value, context={_OPT_IN_KEY: True})
    assert validated == valid_value


@pytest.mark.parametrize(
    'string_format,valid_value',
    [
        (string_formats.Handle, 'alice.bsky.social'),
        (string_formats.Did, 'did:plc:z72i7hdynmk6r22z27h6tvur'),
        (string_formats.Nsid, 'app.bsky.feed.post'),
        (string_formats.Language, 'en'),
        (string_formats.RecordKey, 'self'),
        (string_formats.Cid, 'bafyreidfayvfuwqa7qlnopdjiqrxzs6blmoeu4rujcjtnci5beludirz2a'),
        (string_formats.AtUri, 'at://did:plc:z72i7hdynmk6r22z27h6tvur/app.bsky.feed.post/3jzfcijpj2z2a'),
        (string_formats.SpaceRef, 'at:space/did:plc:z72i7hdynmk6r22z27h6tvur/com.example.group/default'),
        (string_formats.DateTime, '2024-01-01T00:00:00Z'),
        (string_formats.Tid, '3jzfcijpj2z2a'),
    ],
)
def test_string_format_rejects_trailing_newline(string_format: t.Any, valid_value: str) -> None:
    """A pattern ending in ``$`` also matches before a final newline, which must not be accepted."""
    SomeTypeAdapter = TypeAdapter(string_format)
    assert SomeTypeAdapter.validate_python(valid_value, context={_OPT_IN_KEY: True}) == valid_value

    with pytest.raises(ValidationError):
        SomeTypeAdapter.validate_python(f'{valid_value}\n', context={_OPT_IN_KEY: True})


@pytest.mark.parametrize(
    ('pattern_name', 'field_name'),
    [
        ('AT_URI_RE', 'at_uri'),
        ('CID_RE', 'cid'),
        ('DID_RE', 'did'),
        ('DOMAIN_RE', 'handle'),
        ('LANG_RE', 'language'),
        ('TID_RE', 'tid'),
    ],
)
def test_public_patterns(pattern_name: str, field_name: str) -> None:
    pattern: re.Pattern[str] = getattr(string_formats, pattern_name)

    assert all(pattern.search(value) for value in read_test_data()['valid'][field_name])
    assert not any(pattern.search(value) for value in _get_short_values('invalid', field_name))


@pytest.mark.parametrize(
    ('tag', 'groups'), [('en', ('en', None)), ('pt-BR', ('pt', '-BR')), ('x-private', ('x', '-private'))]
)
def test_language_pattern_groups(tag: str, groups: t.Tuple[str, t.Optional[str]]) -> None:
    match = string_formats.LANG_RE.match(tag)

    assert match is not None
    assert match.group(1, 2) == groups


@pytest.mark.parametrize('valid_tid', ['a222222222222', 'j222222222222', 'aaaaaaaaaaaaa', '2222222222222'])
def test_tid_valid_first_letters(valid_tid: str) -> None:
    """Test that TIDs starting with a-j (high bit of the 64-bit value is 0) are accepted.

    The interop test files do not cover valid TIDs starting with a letter.
    """
    TidTypeAdapter = TypeAdapter(string_formats.Tid)
    assert TidTypeAdapter.validate_python(valid_tid, context={_OPT_IN_KEY: True}) == valid_tid


@pytest.mark.parametrize('invalid_tid', ['k222222222222', '1222222222222', '8222222222222'])
def test_tid_invalid_first_letters(invalid_tid: str) -> None:
    """Test that TIDs starting with k-z or non-base32-sortable chars are rejected."""
    TidTypeAdapter = TypeAdapter(string_formats.Tid)
    with pytest.raises(ValidationError):
        TidTypeAdapter.validate_python(invalid_tid, context={_OPT_IN_KEY: True})


@pytest.mark.parametrize(
    'valid_space_uri',
    [
        'at:space/did:plc:asdf123/com.example.group/default',
        'at:space/did:plc:asdf123/com.example.group/default/did:plc:user1/com.atproto.feed.post/abc123',
        'at:space/did:web:example.com/com.example.group/self_/did:web:localhost%3A1234/com.atproto.feed.post/~',
    ],
)
def test_at_uri_valid_space_uris(valid_space_uri: str) -> None:
    """Test that AT-URIs of a space and of a record in a space are accepted.

    The interop test files do not cover space URIs.
    """
    AtUriTypeAdapter = TypeAdapter(string_formats.AtUri)
    assert AtUriTypeAdapter.validate_python(valid_space_uri, context={_OPT_IN_KEY: True}) == valid_space_uri


@pytest.mark.parametrize(
    'invalid_space_uri',
    [
        'at://did:plc:asdf123/space/com.example.group/default',
        'at:space/did:plc:asdf123',
        'at:space/did:plc:asdf123/com.example.group',
        'at:space/did:plc:asdf123/short/default',
        'at:space/did:plc:asdf123/com.example.group/..',
        'at:space/user.bsky.social/com.example.group/default',
        'at:space/did:plc:asdf123/com.example.group/default/',
        'at:space/did:plc:asdf123/com.example.group/default?foo=bar',
        'at:space/did:plc:asdf123/com.example.group/default#/frag',
        'at:space/did:plc:asdf123/com.example.group/default/did:plc:user1',
        'at:space/did:plc:asdf123/com.example.group/default/did:plc:user1/com.atproto.feed.post',
        'at:space/did:plc:asdf123/com.example.group/default/did:plc:user1/short/abc123',
        'at:space/did:plc:asdf123/com.example.group/default/user.bsky.social/com.atproto.feed.post/abc123',
    ],
)
def test_at_uri_invalid_space_uris(invalid_space_uri: str) -> None:
    """Test that AT-URIs with a malformed space path are rejected."""
    AtUriTypeAdapter = TypeAdapter(string_formats.AtUri)
    with pytest.raises(ValidationError, match='Invalid AT-URI'):
        AtUriTypeAdapter.validate_python(invalid_space_uri, context={_OPT_IN_KEY: True})


def test_space_ref_rejects_record_uri() -> None:
    """Test that the AT-URI of a record in a space is not a space reference."""
    record_uri = 'at:space/did:plc:asdf123/com.example.group/default/did:plc:user1/com.atproto.feed.post/abc123'

    SpaceRefTypeAdapter = TypeAdapter(string_formats.SpaceRef)
    with pytest.raises(ValidationError, match='Invalid space reference'):
        SpaceRefTypeAdapter.validate_python(record_uri, context={_OPT_IN_KEY: True})


@pytest.mark.parametrize(
    'valid_value',
    [
        'test.bsky.social',
        'did:plc:1234abcd',
        'app.bsky.feed.post',
        'at://user.bsky.social/posts/123',
        'at:space/did:plc:1234abcd/com.example.group/default',
        'bafyreidfayvfuwqa2beehqn7axeeeaej5aqvaowxgwcdt2rw',
        '2023-01-01T12:00:00Z',
        '3jqvenncqkgbm',
        'valid-key',
        'https://example.com',
        'en-US',
    ],
)
def test_generic_string_format_validation(valid_value: str) -> None:
    """Test that ATProtoString accepts each valid string format."""

    validated = TypeAdapter(string_formats.AtProtoString).validate_python(valid_value, context={_OPT_IN_KEY: True})
    assert validated == valid_value


def test_get_or_create_with_strict_validation(valid_data: t.Dict[str, str], invalid_data: t.Dict[str, str]) -> None:
    """Test that get_or_create uses strict validation."""

    class FooModel(BaseModel):
        handle: string_formats.Handle
        did: string_formats.Did

    # Test valid data passes
    instance = get_or_create(
        {'handle': valid_data['handle'], 'did': valid_data['did']}, FooModel, strict_string_format=True
    )
    assert isinstance(instance, FooModel)
    assert instance.handle == valid_data['handle']
    assert instance.did == valid_data['did']

    # Test invalid handle fails
    with pytest.raises(ModelError) as exc_info:
        get_or_create({'handle': invalid_data['handle'], 'did': valid_data['did']}, FooModel, strict_string_format=True)
    assert 'must be a domain name' in str(exc_info.value)

    # Test invalid did fails
    with pytest.raises(ModelError) as exc_info:
        get_or_create({'handle': valid_data['handle'], 'did': invalid_data['did']}, FooModel, strict_string_format=True)
    assert 'must be in format did:method:identifier' in str(exc_info.value)

    # Test that validation is skipped when strict_string_format=False
    instance = get_or_create(
        {'handle': invalid_data['handle'], 'did': invalid_data['did']}, FooModel, strict_string_format=False
    )
    assert isinstance(instance, FooModel)
    assert instance.handle == invalid_data['handle']
    assert instance.did == invalid_data['did']


@pytest.mark.parametrize('string_format_name', ['handle', 'did'])  # at-identifier: either a Handle or a DID
def test_at_identifier_type(
    string_format_name: str, valid_data: t.Dict[str, str], invalid_data: t.Dict[str, str]
) -> None:
    """Test `string_formats.AtIdentifier` validation."""

    class FooModel(BaseModel):
        at_identifier: string_formats.AtIdentifier

    # Test valid data passes
    instance = get_or_create({'at_identifier': valid_data[string_format_name]}, FooModel, strict_string_format=True)
    assert isinstance(instance, FooModel)
    assert instance.at_identifier == valid_data[string_format_name]

    # Test invalid data fails
    with pytest.raises(ModelError) as exc_info:
        get_or_create({'at_identifier': invalid_data[string_format_name]}, FooModel, strict_string_format=True)
    assert 'Invalid handle' in str(exc_info.value)
    assert 'Invalid DID' in str(exc_info.value)


@pytest.mark.parametrize(
    'valid_uri',
    [
        'https://example.com/path?query=1#fragment',
        'https://example.com/a%20b',
        'did:plc:asdf123',
        'mailto:user@example.com',
    ],
)
def test_uri_valid(valid_uri: str) -> None:
    """Test that URIs with and without an authority are accepted."""
    UriTypeAdapter = TypeAdapter(string_formats.Uri)
    assert UriTypeAdapter.validate_python(valid_uri, context={_OPT_IN_KEY: True}) == valid_uri


@pytest.mark.parametrize(
    'invalid_uri',
    [
        'https://example.com/path\n',
        'https://example.com/path\r\n',
        '\nhttps://example.com',
        'https://exa\nmple.com',
        'https://example.com/a\tb',
        'https://example.com/a b',
        'https://example.com/a\u00a0b',
    ],
)
def test_uri_rejects_whitespace(invalid_uri: str) -> None:
    """Test that whitespace is rejected anywhere in a URI."""
    UriTypeAdapter = TypeAdapter(string_formats.Uri)
    assert UriTypeAdapter.validate_python(invalid_uri) == invalid_uri

    with pytest.raises(ValidationError, match='not contain whitespace'):
        UriTypeAdapter.validate_python(invalid_uri, context={_OPT_IN_KEY: True})
