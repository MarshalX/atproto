"""Syntax of the lexicon string formats."""

import re
import typing as t
from datetime import datetime, timezone

from atproto_core._syntax import _HANDLE_REGEX, MAX_HANDLE_LENGTH, is_handle
from atproto_core.exceptions import InvalidAtUriError, InvalidNsidError
from atproto_core.nsid import validate_nsid as validate_core_nsid
from atproto_core.nsid.nsid import _MAX_NSID_LEN
from atproto_core.uri import SpaceRef
from atproto_core.uri.space import (
    _DID_REGEX,
    _RECORD_KEY_REGEX,
    MAX_DID_LENGTH,
    SPACE_URI_PREFIX,
    is_did,
    is_record_key,
)

MAX_URI_LENGTH: t.Final = 8 * 1024
TID_LENGTH: t.Final = 13
MAX_DATETIME_LENGTH: t.Final = 64
MAX_DATETIME_YEAR: t.Final = 9999

# ref: https://www.rfc-editor.org/rfc/rfc5646.html#section-2.1
_LANGUAGE_REGEX: t.Final = re.compile(
    r'(?=(?P<language>[A-Za-z]{1,3})(?P<subtags>-[A-Za-z0-9-]+)?$)'
    r'(?:'
    r'en-GB-oed|sgn-(?:BE-FR|BE-NL|CH-DE)'
    r'|i-(?:ami|bnn|default|enochian|hak|klingon|lux|mingo|navajo|pwn|tao|tay|tsu)'
    r'|[xX](?:-[A-Za-z0-9]{1,8})+'
    r'|[a-z]{2,3}(?:-[A-Za-z]{3}){0,3}'
    r'(?:-[A-Za-z]{4})?'
    r'(?:-(?:[A-Za-z]{2}|[0-9]{3}))?'
    r'(?P<variants>(?:-(?:[A-Za-z0-9]{5,8}|[0-9][A-Za-z0-9]{3}))*)'
    r'(?P<extensions>(?:-[0-9A-WY-Za-wy-z](?:-[A-Za-z0-9]{2,8})+)*)'
    r'(?:-[xX](?:-[A-Za-z0-9]{1,8})+)?'
    r')'
)
_TID_REGEX: t.Final = re.compile(r'[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}')
_CID_REGEX: t.Final = re.compile(r'(?!Qm)[A-Za-z0-9+=]{8,256}')
_URI_REGEX: t.Final = re.compile(r'[A-Za-z][A-Za-z0-9+.-]*:(?!//$)[^\s\x00-\x1f\x7f-\x9f]+')
_NSID_PATTERN: t.Final = (
    r'[a-zA-Z](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
    r'(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+'
    r'\.[a-zA-Z][a-zA-Z0-9]{0,62}'
)
_AT_URI_REGEX: t.Final = re.compile(
    r'at://'
    rf'((?![^/]{{{MAX_DID_LENGTH + 1}}}){_DID_REGEX.pattern}'
    rf'|(?![^/]{{{MAX_HANDLE_LENGTH + 1}}}){_HANDLE_REGEX.pattern})'
    rf'(?:/(?![^/]{{{_MAX_NSID_LEN + 1}}}){_NSID_PATTERN}'
    rf'(?:/(?!\.\.?$){_RECORD_KEY_REGEX.pattern})?'
    r')?'
)
_DATETIME_REGEX: t.Final = re.compile(
    r'(?P<year>[0-9]{4})(?P<seconds>-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-9]{2}:[0-9]{2})'
    r'(?:\.(?P<fraction>[0-9]+))?'
    r'(?P<offset>Z|[+-][0-9]{2}:[0-5][0-9])'
)


def validate_handle(value: str) -> None:
    if not value.isascii():
        raise ValueError('Invalid handle: must contain only ASCII characters')

    if not is_handle(value):
        raise ValueError(
            f'Invalid handle: must be a domain name (e.g. user.bsky.social) with max length {MAX_HANDLE_LENGTH}'
        )


def validate_did(value: str) -> None:
    if len(value) > MAX_DID_LENGTH:
        raise ValueError(f'Invalid DID: must be under {MAX_DID_LENGTH} chars')

    if not is_did(value):
        raise ValueError('Invalid DID: must be in format did:method:identifier (e.g. did:plc:1234abcd)')


def validate_at_identifier(value: str) -> None:
    if value.startswith('did:'):
        validate_did(value)
    else:
        validate_handle(value)


def validate_nsid(value: str) -> None:
    try:
        validate_core_nsid(value)
    except InvalidNsidError as e:
        raise ValueError(str(e)) from None


def validate_language(value: str) -> None:
    match = _LANGUAGE_REGEX.fullmatch(value)
    if not match:
        raise ValueError('Invalid language code: must be a BCP 47 language tag (e.g. en or en-US)')

    variants = (match.group('variants') or '').lower().split('-')[1:]
    singletons = [tag for tag in (match.group('extensions') or '').lower().split('-') if len(tag) == 1]
    if len(set(variants)) != len(variants) or len(set(singletons)) != len(singletons):
        raise ValueError('Invalid language code: must not repeat a variant or an extension')


def validate_record_key(value: str) -> None:
    if not is_record_key(value):
        raise ValueError(
            'Invalid record key: must contain only alphanumeric, dot, underscore, colon, tilde, or hyphen characters'
        )


def validate_cid(value: str) -> None:
    if not _CID_REGEX.fullmatch(value):
        raise ValueError('Invalid CID: must be a CIDv1 of 8 to 256 alphanumeric characters, plus or equals signs')


def validate_at_uri(value: str) -> None:
    if len(value) > MAX_URI_LENGTH:
        raise ValueError(f'Invalid AT-URI: must be at most {MAX_URI_LENGTH} chars')

    if value.startswith(SPACE_URI_PREFIX):
        try:
            SpaceRef.from_uri(value)
        except InvalidAtUriError as e:
            raise ValueError(f'Invalid AT-URI: {e}') from None
    elif not _AT_URI_REGEX.fullmatch(value):
        raise ValueError('Invalid AT-URI: invalid format')


def validate_space_ref(value: str) -> None:
    try:
        SpaceRef.from_str(value)
    except InvalidAtUriError as e:
        raise ValueError(f'Invalid space reference: {e}') from None


def validate_tid(value: str) -> None:
    if not _TID_REGEX.fullmatch(value):
        raise ValueError(f'Invalid TID: must be exactly {TID_LENGTH} lowercase letters/numbers')


def validate_uri(value: str) -> None:
    if len(value) > MAX_URI_LENGTH:
        raise ValueError(f'Invalid URI: must be at most {MAX_URI_LENGTH} chars')

    if not _URI_REGEX.fullmatch(value):
        raise ValueError(
            'Invalid URI: must have a scheme and a body (e.g. https://example.com) '
            'and not contain whitespace or control characters'
        )


def validate_datetime(value: str) -> None:
    if len(value) > MAX_DATETIME_LENGTH:
        raise ValueError(f'Invalid datetime: must be at most {MAX_DATETIME_LENGTH} chars')

    match = _DATETIME_REGEX.fullmatch(value)
    if not match:
        raise ValueError('Invalid datetime: must be like 2024-11-24T06:02:00.000Z, with seconds and a timezone')

    seconds, fraction, offset = match.group('seconds', 'fraction', 'offset')
    if offset == '-00:00':
        raise ValueError('Invalid datetime: -00:00 timezone not allowed')

    # Python 3.10 and older parse neither Z nor a fraction of any other length
    microseconds = f'{(fraction or "")[:6]:0<6}'
    if offset == 'Z':
        offset = '+00:00'

    # datetime has no year 0 and no year 10000, and the calendar repeats every 400 years
    year = int(match.group('year'))
    similar_year = 2000 + year % 400
    try:
        parsed = datetime.fromisoformat(f'{similar_year}{seconds}.{microseconds}{offset}')
    except ValueError as e:
        raise ValueError(f'Invalid datetime: {e!s}') from None

    utc_year = year + parsed.astimezone(timezone.utc).year - similar_year
    if not 0 <= utc_year <= MAX_DATETIME_YEAR:
        raise ValueError(f'Invalid datetime: must be between the years 0 and {MAX_DATETIME_YEAR} in UTC')


STRING_FORMATS: t.Final[t.Dict[str, t.Callable[[str], None]]] = {
    'at-identifier': validate_at_identifier,
    'at-uri': validate_at_uri,
    'cid': validate_cid,
    'datetime': validate_datetime,
    'did': validate_did,
    'handle': validate_handle,
    'language': validate_language,
    'nsid': validate_nsid,
    'record-key': validate_record_key,
    'space-ref': validate_space_ref,
    'tid': validate_tid,
    'uri': validate_uri,
}
"""Validators by the name of the format in a lexicon. Each raises :class:`ValueError`."""
