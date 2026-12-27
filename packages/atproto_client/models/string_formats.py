"""AT Protocol string format validation."""

import re
from collections.abc import Mapping
from functools import wraps
from typing import Annotated, Callable, Union

from atproto_core._strict_lexicon import OPT_IN_KEY as STRICT_LEXICON_KEY
from atproto_core._syntax import _HANDLE_REGEX, MAX_HANDLE_LENGTH, is_handle
from atproto_core.uri.space import _DID_REGEX, _RECORD_KEY_REGEX, MAX_DID_LENGTH
from atproto_lexicon import string_formats
from atproto_lexicon.string_formats import (
    _AT_URI_REGEX,
    _CID_REGEX,
    _LANGUAGE_REGEX,
    _TID_REGEX,
    MAX_URI_LENGTH,
    TID_LENGTH,
)
from pydantic import BeforeValidator, Field, ValidationInfo
from typing_extensions import Literal, TypeAliasType

__all__ = [
    'AT_URI_RE',
    'CID_RE',
    'DID_RE',
    'DOMAIN_RE',
    'INVALID_RECORD_KEYS',
    'LANG_RE',
    'MAX_AT_URI_LENGTH',
    'MAX_DID_LENGTH',
    'MAX_HANDLE_LENGTH',
    'MAX_RECORD_KEY_LENGTH',
    'MAX_URI_LENGTH',
    'MIN_CID_LENGTH',
    'RKEY_RE',
    'TID_LENGTH',
    'TID_RE',
    'AtIdentifier',
    'AtProtoString',
    'AtUri',
    'Cid',
    'DateTime',
    'Did',
    'Handle',
    'Language',
    'Nsid',
    'RecordKey',
    'SpaceRef',
    'Tid',
    'Uri',
    'is_valid_handle',
    'only_validate_if_strict',
    'validate_at_uri',
    'validate_cid',
    'validate_datetime',
    'validate_did',
    'validate_handle',
    'validate_language',
    'validate_nsid',
    'validate_record_key',
    'validate_space_ref',
    'validate_tid',
    'validate_uri',
]

_OPT_IN_KEY: Literal['strict_string_format'] = 'strict_string_format'

MAX_RECORD_KEY_LENGTH: int = 512
MIN_CID_LENGTH: int = 8
MAX_AT_URI_LENGTH: int = MAX_URI_LENGTH
INVALID_RECORD_KEYS: set[str] = {'.', '..'}


DOMAIN_RE: re.Pattern[str]
DID_RE: re.Pattern[str]
LANG_RE: re.Pattern[str]
RKEY_RE: re.Pattern[str]
TID_RE: re.Pattern[str]
CID_RE: re.Pattern[str]
AT_URI_RE: re.Pattern[str]

_PATTERNS: dict[str, re.Pattern[str]] = {
    'DOMAIN_RE': _HANDLE_REGEX,
    'DID_RE': _DID_REGEX,
    'LANG_RE': _LANGUAGE_REGEX,
    'RKEY_RE': _RECORD_KEY_REGEX,
    'TID_RE': _TID_REGEX,
    'CID_RE': _CID_REGEX,
    'AT_URI_RE': _AT_URI_REGEX,
}


# the validators do not use the anchored patterns, so these compile on first access
def __getattr__(name: str) -> re.Pattern[str]:
    if name not in _PATTERNS:
        raise AttributeError(f'module {__name__!r} has no attribute {name!r}')

    pattern = re.compile(f'^{_PATTERNS[name].pattern}$')
    globals()[name] = pattern
    return pattern


def _is_strict(context: object) -> bool:
    """Whether the validation context opts into string format validation. Strict lexicon validation implies it."""
    if not isinstance(context, Mapping):
        return False

    return bool(context.get(_OPT_IN_KEY) or context.get(STRICT_LEXICON_KEY))


def only_validate_if_strict(validate_fn: Callable[..., str]) -> Callable[..., str]:
    """Skip pydantic validation if not opting into strict validation via context."""

    @wraps(validate_fn)
    def wrapper(v: str, info: ValidationInfo) -> str:
        # runs for every string format field of every model, so the common dict context skips the call
        context: object = info.context
        if type(context) is dict:
            is_strict: object = context.get(_OPT_IN_KEY) or context.get(STRICT_LEXICON_KEY)
        else:
            is_strict = _is_strict(context)

        # the type is checked after the format, so a value of another type is left for that check to reject
        return validate_fn(v, info) if is_strict and isinstance(v, str) else v

    return wrapper


def is_valid_handle(v: str) -> bool:
    """Check if the string is a syntactically valid AT Protocol Handle Identifier.

    Args:
        v: The handle to check (e.g. alice.bsky.social)

    Returns:
        :obj:`True` if the handle is valid, :obj:`False` otherwise.
    """
    return is_handle(v)


@only_validate_if_strict
def validate_handle(v: str, _: ValidationInfo) -> str:
    """Validate an AT Protocol Handle Identifier.

    A handle must be a valid domain name with:

    - 2+ segments separated by dots

    - ASCII alphanumeric characters and hyphens only

    - 1-63 chars per segment

    - Max 253 chars total

    - Last segment cannot start with a digit

    Args:
        v: The handle to validate (e.g. alice.bsky.social)

    Returns:
        The validated handle

    Raises:
        ValueError: If handle format is invalid
    """
    string_formats.validate_handle(v)
    return v


@only_validate_if_strict
def validate_did(v: str, _: ValidationInfo) -> str:
    """Validate a Decentralized Identifiers (DID).

    A DID must follow the pattern:

    - Format: did:method:identifier

    - Method must be lowercase letters

    - Identifier allows alphanumeric chars, dots, underscores, hyphens, and percent

    - Max 2KB length

    - No /?#[]@ characters allowed

    Args:
        v: The DID to validate (e.g. did:plc:z72i7hdynmk6r22z27h6tvur)

    Returns:
        The validated DID

    Raises:
        ValueError: If DID format is invalid
    """
    string_formats.validate_did(v)
    return v


@only_validate_if_strict
def validate_nsid(v: str, _: ValidationInfo) -> str:
    """Validate an AT Protocol NSID (Namespaced Identifier).

    An NSID must have:

    - 3+ segments separated by dots

    - Reversed domain name (lowercase alphanumeric + hyphen)

    - Name segment (letters only)

    - Max 317 chars total

    - No segments ending in numbers except last segment

    - No @_*#! special characters

    - Max 63 chars per segment

    - Non-leading digits are allowed in the name (last) segment

    Args:
        v: The NSID to validate (e.g. app.bsky.feed.post)

    Returns:
        The validated NSID

    Raises:
        ValueError: If NSID format is invalid
    """
    string_formats.validate_nsid(v)
    return v


@only_validate_if_strict
def validate_language(v: str, _: ValidationInfo) -> str:
    """Validate a BCP 47 language tag.

    Must be:

    - A well-formed tag with a lowercase 2-3 letter language code

    - Or a private-use tag, such as x-private, or a grandfathered one, such as i-klingon

    - Without repeated variants and extensions

    Args:
        v: The language code to validate (e.g. en or en-US)

    Returns:
        The validated language code

    Raises:
        ValueError: If language code format is invalid
    """
    string_formats.validate_language(v)
    return v


@only_validate_if_strict
def validate_record_key(v: str, _: ValidationInfo) -> str:
    """Validate an AT Protocol Record Key (rkey).

    A record key must:

    - Be 1-512 characters

    - Contain only alphanumeric chars, dots, underscores, colons, tildes, or hyphens

    - Not be "." or ".."

    Args:
        v: The record key to validate (e.g. 3jxtb5w2hkt2m)

    Returns:
        The validated record key

    Raises:
        ValueError: If record key format is invalid
    """
    string_formats.validate_record_key(v)
    return v


@only_validate_if_strict
def validate_cid(v: str, _: ValidationInfo) -> str:
    """Validate a Content Identifier (CID).

    Must be:

    - 8-256 characters

    - Alphanumeric characters, plus and equals signs only

    - Not a CIDv0, which starts with Qm

    Args:
        v: The CID to validate (e.g. bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi)

    Returns:
        The validated CID

    Raises:
        ValueError: If CID format is invalid
    """
    string_formats.validate_cid(v)
    return v


@only_validate_if_strict
def validate_at_uri(v: str, _: ValidationInfo) -> str:
    """Validate an AT Protocol URI.

    Must follow pattern:

    - Starts with at://

    - Contains handle or DID

    - Optional /collection/record-key path

    - Or at:space/ followed by did/space-type/space-key and an optional /did/collection/record-key path

    - Max 8KB length

    - No query parameters or fragments

    Args:
        v: The AT-URI to validate (e.g. at://alice.bsky.social/app.bsky.feed.post/3jxtb5w2hkt2m)

    Returns:
        The validated AT-URI

    Raises:
        ValueError: If AT-URI format is invalid
    """
    string_formats.validate_at_uri(v)
    return v


@only_validate_if_strict
def validate_space_ref(v: str, _: ValidationInfo) -> str:
    """Validate an AT Protocol space reference.

    Must follow pattern:

    - Starts with at:space/

    - Contains DID

    - Followed by /space-type/space-key path

    - Space type is an NSID

    - Space key follows the record key syntax

    - No query parameters or fragments

    Args:
        v: The space reference to validate (e.g. at:space/did:plc:z72i7hdynmk6r22z27h6tvur/com.example.group/default)

    Returns:
        The validated space reference

    Raises:
        ValueError: If space reference format is invalid
    """
    string_formats.validate_space_ref(v)
    return v


@only_validate_if_strict
def validate_datetime(v: str, _: ValidationInfo) -> str:
    """Validate an ISO 8601/RFC 3339 datetime string.

    Requirements:

    - Must use uppercase T as time separator

    - Must include seconds (HH:MM:SS)

    - Must have timezone (Z or ±HH:MM)

    - No -00:00 timezone allowed

    - Valid fractional seconds format if used (any precision)

    - No whitespace allowed

    - Years can have leading zeros

    - Maximum 64 characters

    - Must be between the years 0000 and 9999 in UTC

    Args:
        v: The datetime string to validate (e.g. 2024-11-24T06:02:00Z)

    Returns:
        The validated datetime string

    Raises:
        ValueError: If datetime format is invalid
    """
    string_formats.validate_datetime(v)
    return v


@only_validate_if_strict
def validate_tid(v: str, _: ValidationInfo) -> str:
    """Validate an AT Protocol TID (Timestamp Identifiers).

    Must be:

    - Exactly 13 characters

    - Only lowercase letters and numbers 2-7 (base32-sortable alphabet)

    - First character must be one of 234567abcdefghij so that the 65-bit
      base32 encoding fits in a 64-bit integer

    Args:
        v: The TID to validate (e.g. 3jxtb5w2hkt2m)

    Returns:
        The validated TID

    Raises:
        ValueError: If TID format is invalid
    """
    string_formats.validate_tid(v)
    return v


@only_validate_if_strict
def validate_uri(v: str, _: ValidationInfo) -> str:
    """Validate a standard URI.

    Requirements:

    - Must have a scheme starting with a letter

    - Must have authority (netloc) or path/query/fragment

    - Max 8KB length

    - No whitespace or control characters allowed

    Args:
        v: The URI to validate (e.g. https://example.com/path)

    Returns:
        The validated URI

    Raises:
        ValueError: If URI format is invalid
    """
    string_formats.validate_uri(v)
    return v


# Named aliases, so that a field documents and type-checks as its format rather than as the
# validator wrapped around it.
#: A handle identifier, such as ``alice.bsky.social``.
#: Validated by :func:`validate_handle` when ``strict_string_format=True``.
Handle = TypeAliasType('Handle', Annotated[str, BeforeValidator(validate_handle)])
#: A decentralised identifier, such as ``did:plc:z72i7hdynmk6r22z27h6tvur``.
#: Validated by :func:`validate_did` when ``strict_string_format=True``.
Did = TypeAliasType('Did', Annotated[str, BeforeValidator(validate_did)])
#: A namespaced identifier naming a lexicon, such as ``app.bsky.feed.post``.
#: Validated by :func:`validate_nsid` when ``strict_string_format=True``.
Nsid = TypeAliasType('Nsid', Annotated[str, BeforeValidator(validate_nsid)])
#: An IETF language tag, such as ``en`` or ``pt-BR``.
#: Validated by :func:`validate_language` when ``strict_string_format=True``.
Language = TypeAliasType('Language', Annotated[str, BeforeValidator(validate_language)])
#: The key identifying a record within its collection.
#: Validated by :func:`validate_record_key` when ``strict_string_format=True``.
RecordKey = TypeAliasType('RecordKey', Annotated[str, BeforeValidator(validate_record_key)])
#: A content identifier.
#: Validated by :func:`validate_cid` when ``strict_string_format=True``.
Cid = TypeAliasType('Cid', Annotated[str, BeforeValidator(validate_cid)])
#: An ``at://`` URI addressing a repository, collection or record,
#: or an ``at:space/`` URI addressing a space or a record in it.
#: Validated by :func:`validate_at_uri` when ``strict_string_format=True``.
AtUri = TypeAliasType('AtUri', Annotated[str, BeforeValidator(validate_at_uri)])
#: A reference to a space, such as ``at:space/did:plc:z72i7hdynmk6r22z27h6tvur/com.example.group/default``.
#: Validated by :func:`validate_space_ref` when ``strict_string_format=True``.
SpaceRef = TypeAliasType('SpaceRef', Annotated[str, BeforeValidator(validate_space_ref)])
# see https://github.com/python-pendulum/pendulum/issues/844
#: An ISO 8601 timestamp.
#: Validated by :func:`validate_datetime` when ``strict_string_format=True``.
DateTime = TypeAliasType('DateTime', Annotated[str, BeforeValidator(validate_datetime)])
#: A timestamp identifier, the usual shape of a record key.
#: Validated by :func:`validate_tid` when ``strict_string_format=True``.
Tid = TypeAliasType('Tid', Annotated[str, BeforeValidator(validate_tid)])
#: A URI with a scheme and an authority or path.
#: Validated by :func:`validate_uri` when ``strict_string_format=True``.
Uri = TypeAliasType('Uri', Annotated[str, BeforeValidator(validate_uri)])

#: Either a :obj:`Handle` or a :obj:`Did`.
AtIdentifier = TypeAliasType('AtIdentifier', Union[Handle, Did])

# Any valid ATProto string format
#: Any of the AT Protocol string formats.
AtProtoString = TypeAliasType(
    'AtProtoString',
    Annotated[
        Union[Handle, Did, Nsid, AtUri, SpaceRef, Cid, DateTime, Tid, RecordKey, Uri, Language],
        Field(description='ATProto string format'),
    ],
)
