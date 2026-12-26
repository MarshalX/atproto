"""Syntax of the lexicon string formats."""

import re
import typing as t
from datetime import datetime, timezone
from urllib.parse import urlparse

from atproto_core._syntax import MAX_HANDLE_LENGTH, is_handle
from atproto_core.exceptions import InvalidAtUriError, InvalidNsidError
from atproto_core.nsid import validate_nsid as validate_core_nsid
from atproto_core.uri import SpaceRef
from atproto_core.uri.space import MAX_DID_LENGTH, SPACE_URI_PREFIX, is_did, is_record_key

MAX_URI_LENGTH: t.Final = 8 * 1024
TID_LENGTH: t.Final = 13
MAX_DATETIME_LENGTH: t.Final = 64
MAX_DATETIME_YEAR: t.Final = 9999

# A private-use tag (RFC 5646 section 2.2.7) has no language subtag, and its singleton is case-insensitive
_LANGUAGE_REGEX: t.Final = re.compile(r'(i|[a-z]{2,3})(-[A-Za-z0-9-]+)?|[xX](-[A-Za-z0-9]{1,8})+')
_TID_REGEX: t.Final = re.compile(r'[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}')
_CID_REGEX: t.Final = re.compile(r'[A-Za-z0-9+]{8,}')
_AT_URI_REGEX: t.Final = re.compile(
    r'at://'
    r'('
    r'did:[a-z]+:[a-zA-Z0-9.-]+'
    r'|'
    r'[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
    r'(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*'
    r'\.[a-zA-Z][a-zA-Z0-9-]*'
    r')'
    r'(?:'
    r'/[a-z][a-zA-Z0-9-]*(?:\.[a-z][a-zA-Z0-9-]*)*\.[a-zA-Z][a-zA-Z0-9-]*'
    r'(?:/(?!\.\.?(?:/|$))[A-Za-z0-9._:~-]+)?'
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

    encoded_chars = value.split('%')[1:]
    if any(len(encoded) < 2 or not encoded[:2].isalnum() for encoded in encoded_chars):
        raise ValueError('Invalid DID: invalid percent-encoding')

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
    if not _LANGUAGE_REGEX.fullmatch(value):
        raise ValueError('Invalid language code: must be ISO language code (e.g. en or en-US)')


def validate_record_key(value: str) -> None:
    if not is_record_key(value):
        raise ValueError(
            'Invalid record key: must contain only alphanumeric, dot, underscore, colon, tilde, or hyphen characters'
        )


def validate_cid(value: str) -> None:
    if not _CID_REGEX.fullmatch(value):
        raise ValueError('Invalid CID: must be a valid Content Identifier with minimum length 8')

    if value.startswith('Qm'):
        raise ValueError('Invalid CID: CIDv0 is not supported, use CIDv1')


def validate_at_uri(value: str) -> None:
    if len(value) >= MAX_URI_LENGTH:
        raise ValueError(f'Invalid AT-URI: must be under {MAX_URI_LENGTH} chars')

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
    if len(value) >= MAX_URI_LENGTH or re.search(r'\s', value):
        raise ValueError(f'Invalid URI: must be under {MAX_URI_LENGTH} chars and not contain whitespace')

    parsed = urlparse(value)
    has_scheme = bool(parsed.scheme) and parsed.scheme[0].isalpha()
    if not has_scheme or not (parsed.netloc or parsed.path or parsed.query or parsed.fragment):
        raise ValueError('Invalid URI: must be a valid URI with scheme and authority/path (e.g. https://example.com)')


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
