"""AT Protocol string format validation."""

import re
from collections.abc import Mapping
from datetime import datetime
from functools import wraps
from typing import Annotated, Callable, Union
from urllib.parse import urlparse

from atproto_core.exceptions import InvalidAtUriError, InvalidNsidError
from atproto_core.nsid import validate_nsid as atproto_core_validate_nsid
from atproto_core.uri import SpaceRef as AtProtoCoreSpaceRef
from atproto_core.uri.space import SPACE_URI_PREFIX
from pydantic import BeforeValidator, Field, ValidationInfo
from typing_extensions import Literal, TypeAliasType

_OPT_IN_KEY: Literal['strict_string_format'] = 'strict_string_format'

# constants
MAX_HANDLE_LENGTH: int = 253
MAX_RECORD_KEY_LENGTH: int = 512
MAX_URI_LENGTH: int = 8 * 1024
MIN_CID_LENGTH: int = 8
TID_LENGTH: int = 13
INVALID_RECORD_KEYS: set[str] = {'.', '..'}
MAX_DID_LENGTH: int = 2048  # Method-specific identifier max length
MAX_AT_URI_LENGTH: int = 8 * 1024

# patterns
DOMAIN_RE = re.compile(
    r'^'
    r'([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)'  # First/middle segments
    r'+'  # One or more of those segments
    r'[a-zA-Z]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'  # TLD: must start with letter, then optional chars
    r'$'
)
DID_RE = re.compile(
    r'^did:'  # Required prefix
    r'[a-z]+:'  # method-name (lowercase only)
    r'[a-zA-Z0-9._:%-]*'  # method-specific-id with allowed chars
    r'[a-zA-Z0-9._-]$'  # must end with allowed char (not : or %)
)
LANG_RE = re.compile(r'^(i|[a-z]{2,3})(-[A-Za-z0-9-]+)?$')
RKEY_RE = re.compile(r'^[A-Za-z0-9._:~-]{1,512}$')
TID_RE = re.compile(rf'^[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{{{TID_LENGTH - 1}}}$')
CID_RE = re.compile(r'^[A-Za-z0-9+]{8,}$')
AT_URI_RE = re.compile(
    r'^at://'  # Must start with at://
    r'('  # Authority group start
    # For DIDs: Only allowed chars are letters, numbers, period, hyphen, and percent
    r'did:[a-z]+:[a-zA-Z0-9.-]+'  # Notice removed underscore from allowed chars
    r'|'  # or
    # Handle: require 2+ segments, TLD can't start with digit
    r'[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'  # First segment
    r'(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*'  # Middle segments
    r'\.[a-zA-Z][a-zA-Z0-9-]*'  # TLD must start with letter
    r')'  # Authority group end
    r'(?:'  # Optional path group
    # NSID: Match core validator rules - last segment must start with letter then allow letters/numbers/hyphens
    r'/[a-z][a-zA-Z0-9-]*(?:\.[a-z][a-zA-Z0-9-]*)*\.[a-zA-Z][a-zA-Z0-9-]*'  # NSID
    r'(?:/(?!\.\.?(?:/|$))[A-Za-z0-9._:~-]+)?'  # Record key: must not be . or .. and must not be empty
    r')?$'
)


def _is_strict(info: ValidationInfo) -> bool:
    """Whether the caller opted into string format validation through the validation context.

    Runs for every string format field of every model, so the common `dict` context is checked
    without the (comparatively expensive) `Mapping` ABC lookup.
    """
    context: object = info.context if info else None
    if isinstance(context, (dict, Mapping)):
        opted_in: object = context.get(_OPT_IN_KEY, False)
        return bool(opted_in)

    return False


class _NamedValidator:
    """Decorator to add a __str__ attribute to a validation function."""

    def __init__(self, validate_fn: Callable[..., str]) -> None:
        self.validate_fn = validate_fn
        # the opt-in gate is applied here, so skip the `only_validate_if_strict` wrapper frame
        self._strict_fn: Callable[..., str] = getattr(validate_fn, '__wrapped__', validate_fn)

    def __call__(self, v: str, info: ValidationInfo) -> str:
        # runs for every string format field of every model, so the common dict context skips the call
        context: object = info.context
        is_strict = context.get(_OPT_IN_KEY) if type(context) is dict else _is_strict(info)
        return self._strict_fn(v, info) if is_strict else v

    def __str__(self) -> str:
        func_str = f':func:`string_formats.{self.validate_fn.__name__}`'
        return f'Validated by {func_str} when `strict_string_format=True`'


def only_validate_if_strict(validate_fn: Callable[..., str]) -> Callable[..., str]:
    """Skip pydantic validation if not opting into strict validation via context."""

    @wraps(validate_fn)
    def wrapper(v: str, info: ValidationInfo) -> str:
        """Could likely be generalized to support arbitrary signatures."""
        if _is_strict(info):
            return validate_fn(v, info)
        return v

    return wrapper


def is_valid_handle(v: str) -> bool:
    """Check if the string is a syntactically valid AT Protocol Handle Identifier.

    Args:
        v: The handle to check (e.g. alice.bsky.social)

    Returns:
        :obj:`True` if the handle is valid, :obj:`False` otherwise.
    """
    return len(v) <= MAX_HANDLE_LENGTH and DOMAIN_RE.fullmatch(v) is not None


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
    # Check ASCII first
    if not v.isascii():
        raise ValueError('Invalid handle: must contain only ASCII characters')

    # Use the spec's reference regex
    if not is_valid_handle(v):
        raise ValueError(
            f'Invalid handle: must be a domain name (e.g. user.bsky.social) with max length {MAX_HANDLE_LENGTH}'
        )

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

    - Valid percent-encoding if used

    Args:
        v: The DID to validate (e.g. did:plc:z72i7hdynmk6r22z27h6tvur)

    Returns:
        The validated DID

    Raises:
        ValueError: If DID format is invalid
    """
    # Check length first
    if len(v) > MAX_DID_LENGTH:
        raise ValueError(f'Invalid DID: must be under {MAX_DID_LENGTH} chars')

    # Check for invalid characters
    if any(c in v for c in '/?#[]@'):
        raise ValueError('Invalid DID: cannot contain /, ?, #, [, ], or @ characters')

    # Check for invalid percent encoding
    if '%' in v:
        percent_segments = v.split('%')[1:]
        for segment in percent_segments:
            if len(segment) < 2 or not segment[:2].isalnum():
                raise ValueError('Invalid DID: invalid percent-encoding')

    # Check against regex pattern
    if not DID_RE.fullmatch(v):
        raise ValueError('Invalid DID: must be in format did:method:identifier (e.g. did:plc:1234abcd)')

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
    try:
        atproto_core_validate_nsid(v)
        return v
    except InvalidNsidError as e:
        raise ValueError(str(e)) from None


@only_validate_if_strict
def validate_language(v: str, _: ValidationInfo) -> str:
    """Validate an ISO language code.

    Must match pattern:

    - 2-3 letter language code or 'i'

    - Optional subtag with alphanumeric chars and hyphens

    Args:
        v: The language code to validate (e.g. en or en-US)

    Returns:
        The validated language code

    Raises:
        ValueError: If language code format is invalid
    """
    if not LANG_RE.fullmatch(v):
        raise ValueError('Invalid language code: must be ISO language code (e.g. en or en-US)')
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
    if v in INVALID_RECORD_KEYS or not RKEY_RE.fullmatch(v):
        raise ValueError(
            'Invalid record key: must contain only alphanumeric, dot, underscore, colon, tilde, or hyphen characters'
        )
    return v


@only_validate_if_strict
def validate_cid(v: str, _: ValidationInfo) -> str:
    """Validate a Content Identifier (CID).

    Must be:

    - Minimum 8 characters

    - Alphanumeric characters and plus signs only

    Args:
        v: The CID to validate (e.g. bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi)

    Returns:
        The validated CID

    Raises:
        ValueError: If CID format is invalid
    """
    if not CID_RE.fullmatch(v):
        raise ValueError('Invalid CID: must be a valid Content Identifier with minimum length 8')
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
    if len(v) >= MAX_AT_URI_LENGTH:
        raise ValueError(f'Invalid AT-URI: must be under {MAX_AT_URI_LENGTH} chars')

    if v.startswith(SPACE_URI_PREFIX):
        try:
            AtProtoCoreSpaceRef.from_uri(v)
            return v
        except InvalidAtUriError as e:
            raise ValueError(f'Invalid AT-URI: {e}') from None

    if not AT_URI_RE.fullmatch(v):
        raise ValueError('Invalid AT-URI: invalid format')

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
    try:
        AtProtoCoreSpaceRef.from_str(v)
        return v
    except InvalidAtUriError as e:
        raise ValueError(f'Invalid space reference: {e}') from None


@only_validate_if_strict
def validate_datetime(v: str, _: ValidationInfo) -> str:  # noqa: C901
    """Validate an ISO 8601/RFC 3339 datetime string.

    Requirements:

    - Must use uppercase T as time separator

    - Must include seconds (HH:MM:SS)

    - Must have timezone (Z or ±HH:MM)

    - No -00:00 timezone allowed

    - Valid fractional seconds format if used (any precision)

    - No whitespace allowed

    - Years can have leading zeros

    Args:
        v: The datetime string to validate (e.g. 2024-11-24T06:02:00Z)

    Returns:
        The validated datetime string

    Raises:
        ValueError: If datetime format is invalid
    """
    # Must not have whitespace
    if v != v.strip():
        raise ValueError('Invalid datetime: no whitespace allowed')

    # Must contain uppercase T
    if 'T' not in v:
        raise ValueError('Invalid datetime: must contain uppercase T separator')

    # Split into date and time parts
    try:
        time_str = v.split('T')[1]
    except IndexError:
        raise ValueError('Invalid datetime: invalid format') from None

    # Extract the time part before any timezone
    if 'Z' in time_str:
        time_part = time_str.split('Z')[0]
    elif '+' in time_str:
        time_part = time_str.split('+')[0]
    elif '-' in time_str:
        # Find the last '-' in case year is negative
        time_part = time_str.rsplit('-', 1)[0]
    else:
        time_part = time_str

    # Check HH:MM:SS format
    time_segments = time_part.split(':')
    if len(time_segments) != 3:
        raise ValueError('Invalid datetime: seconds are required')

    # If has decimal point, must have digits after it
    if '.' in time_segments[2] and not re.search(r'\.\d+', time_segments[2]):
        raise ValueError('Invalid datetime: invalid fractional seconds format')

    # Must have valid timezone
    if v.endswith('-00:00'):
        raise ValueError('Invalid datetime: -00:00 timezone not allowed')

    # Must end with Z or valid timezone offset
    if not (v.endswith('Z') or re.search(r'[+-]\d{2}:\d{2}$', v)):
        raise ValueError('Invalid datetime: must include timezone')

    # Final validation using datetime.fromisoformat
    try:
        # Handle both Z and explicit timezone formats
        datetime_str = v
        if v.endswith('Z'):
            # For Python 3.10 compatibility, normalize fractional seconds to 6 digits
            # see https://docs.python.org/3/whatsnew/3.11.html#datetime and https://github.com/python/cpython/issues/80010
            if '.' in v:
                base, frac = v[:-1].split('.')
                # Pad or truncate to exactly 6 digits
                frac = (frac + '000000')[:6]
                datetime_str = f'{base}.{frac}+00:00'
            else:
                datetime_str = v[:-1] + '+00:00'
        datetime.fromisoformat(datetime_str)
        return v
    except ValueError as e:
        raise ValueError(f'Invalid datetime: {e!s}') from None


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
    if not TID_RE.fullmatch(v):
        raise ValueError(f'Invalid TID: must be exactly {TID_LENGTH} lowercase letters/numbers')
    return v


@only_validate_if_strict
def validate_uri(v: str, _: ValidationInfo) -> str:
    """Validate a standard URI.

    Requirements:

    - Must have a scheme starting with a letter

    - Must have authority (netloc) or path/query/fragment

    - Max 8KB length

    - No whitespace allowed

    - Must follow RFC-3986 format

    Args:
        v: The URI to validate (e.g. https://example.com/path)

    Returns:
        The validated URI

    Raises:
        ValueError: If URI format is invalid
    """
    if len(v) >= MAX_URI_LENGTH or re.search(r'\s', v):
        raise ValueError(f'Invalid URI: must be under {MAX_URI_LENGTH} chars and not contain whitespace')
    parsed = urlparse(v)
    if not (
        parsed.scheme
        and parsed.scheme[0].isalpha()
        and (parsed.netloc or parsed.path or parsed.query or parsed.fragment)
    ):
        raise ValueError('Invalid URI: must be a valid URI with scheme and authority/path (e.g. https://example.com)')
    return v


# Named aliases, so that a field documents and type-checks as its format rather than as the
# validator wrapped around it.
#: A handle identifier, such as ``alice.bsky.social``.
#: Validated by :func:`validate_handle` when ``strict_string_format=True``.
Handle = TypeAliasType('Handle', Annotated[str, BeforeValidator(_NamedValidator(validate_handle))])
#: A decentralised identifier, such as ``did:plc:z72i7hdynmk6r22z27h6tvur``.
#: Validated by :func:`validate_did` when ``strict_string_format=True``.
Did = TypeAliasType('Did', Annotated[str, BeforeValidator(_NamedValidator(validate_did))])
#: A namespaced identifier naming a lexicon, such as ``app.bsky.feed.post``.
#: Validated by :func:`validate_nsid` when ``strict_string_format=True``.
Nsid = TypeAliasType('Nsid', Annotated[str, BeforeValidator(_NamedValidator(validate_nsid))])
#: An IETF language tag, such as ``en`` or ``pt-BR``.
#: Validated by :func:`validate_language` when ``strict_string_format=True``.
Language = TypeAliasType('Language', Annotated[str, BeforeValidator(_NamedValidator(validate_language))])
#: The key identifying a record within its collection.
#: Validated by :func:`validate_record_key` when ``strict_string_format=True``.
RecordKey = TypeAliasType('RecordKey', Annotated[str, BeforeValidator(_NamedValidator(validate_record_key))])
#: A content identifier.
#: Validated by :func:`validate_cid` when ``strict_string_format=True``.
Cid = TypeAliasType('Cid', Annotated[str, BeforeValidator(_NamedValidator(validate_cid))])
#: An ``at://`` URI addressing a repository, collection or record,
#: or an ``at:space/`` URI addressing a space or a record in it.
#: Validated by :func:`validate_at_uri` when ``strict_string_format=True``.
AtUri = TypeAliasType('AtUri', Annotated[str, BeforeValidator(_NamedValidator(validate_at_uri))])
#: A reference to a space, such as ``at:space/did:plc:z72i7hdynmk6r22z27h6tvur/com.example.group/default``.
#: Validated by :func:`validate_space_ref` when ``strict_string_format=True``.
SpaceRef = TypeAliasType('SpaceRef', Annotated[str, BeforeValidator(_NamedValidator(validate_space_ref))])
# see https://github.com/python-pendulum/pendulum/issues/844
#: An ISO 8601 timestamp.
#: Validated by :func:`validate_datetime` when ``strict_string_format=True``.
DateTime = TypeAliasType('DateTime', Annotated[str, BeforeValidator(_NamedValidator(validate_datetime))])
#: A timestamp identifier, the usual shape of a record key.
#: Validated by :func:`validate_tid` when ``strict_string_format=True``.
Tid = TypeAliasType('Tid', Annotated[str, BeforeValidator(_NamedValidator(validate_tid))])
#: A URI with a scheme and an authority or path.
#: Validated by :func:`validate_uri` when ``strict_string_format=True``.
Uri = TypeAliasType('Uri', Annotated[str, BeforeValidator(_NamedValidator(validate_uri))])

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
