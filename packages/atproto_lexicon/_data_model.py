"""The atproto data model, in its JSON form and as decoded from DAG-CBOR."""

import re
import typing as t

import typing_extensions as te
from atproto_core.cid import CID

from atproto_lexicon.exceptions import LexiconValidationError
from atproto_lexicon.params import MAX_INTEGER, MIN_INTEGER

TYPE_KEY: t.Final = '$type'

MAX_DEPTH: t.Final = 128
MAX_NODES: t.Final = 250_000

_LINK_KEY: t.Final = '$link'
_BYTES_KEY: t.Final = '$bytes'
_BLOB_TYPE: t.Final = 'blob'
_BLOB_KEYS: t.Final = frozenset({TYPE_KEY, 'mimeType', 'size', 'ref'})
_LEGACY_BLOB_KEYS: t.Final = frozenset({'cid', 'mimeType'})

_BASE64_REGEX: t.Final = re.compile(r'(?P<digits>[A-Za-z0-9+/]*)={0,2}')
_MAX_NAME_LENGTH_IN_PATH: t.Final = 64


def check_data(value: object, depth: int = 0) -> int:
    """Check that the value belongs to the data model and is not too deep or too large.

    Returns:
        :obj:`int`: Number of values inside, the value itself included.

    Raises:
        :class:`LexiconValidationError`: The value is not acceptable, whatever the lexicon is.
    """
    if isinstance(value, str):
        if not value.isascii():
            _check_unicode(value)
    elif isinstance(value, int):
        if not MIN_INTEGER <= value <= MAX_INTEGER:
            raise LexiconValidationError('integer does not fit in 64 bits')
    elif isinstance(value, dict):
        return _check_object(value, depth)
    elif isinstance(value, list):
        return _check_array(value, depth)
    elif isinstance(value, float):
        raise LexiconValidationError('floats are not allowed')
    elif value is not None and not isinstance(value, (bytes, CID)):
        raise LexiconValidationError('not a type of the data model')

    return 1


def _check_object(value: t.Dict[object, object], depth: int) -> int:
    _check_depth(depth)
    _check_reserved_names(value)

    nodes = 1
    for name, child in value.items():
        if not isinstance(name, str):
            raise LexiconValidationError('property names must be strings')

        try:
            if not name.isascii():
                _check_unicode(name)
            nodes += check_data(child, depth + 1)
        except LexiconValidationError as e:
            e.add_parent(_shorten_name(name))
            raise

    _check_nodes(nodes)
    return nodes


def _check_array(value: t.List[object], depth: int) -> int:
    _check_depth(depth)

    nodes = 1
    for index, item in enumerate(value):
        try:
            nodes += check_data(item, depth + 1)
        except LexiconValidationError as e:
            e.add_parent(index)
            raise

    _check_nodes(nodes)
    return nodes


def _check_depth(depth: int) -> None:
    if depth >= MAX_DEPTH:
        raise LexiconValidationError(f'nested deeper than {MAX_DEPTH} levels')


def _check_nodes(nodes: int) -> None:
    if nodes > MAX_NODES:
        raise LexiconValidationError(f'more than {MAX_NODES} values')


def _check_unicode(value: str) -> None:
    try:
        value.encode()
    except UnicodeEncodeError as e:
        raise LexiconValidationError('not valid Unicode text') from e


def _shorten_name(name: str) -> str:
    printable = name if name.isprintable() else ascii(name)
    if len(printable) <= _MAX_NAME_LENGTH_IN_PATH:
        return printable

    return f'{printable[:_MAX_NAME_LENGTH_IN_PATH]}...'


def _check_reserved_names(value: t.Dict[object, object]) -> None:
    if _LINK_KEY in value:
        if not _is_json_link(value):
            raise LexiconValidationError(f'not a valid {_LINK_KEY} object')
    elif _BYTES_KEY in value:
        if not _is_json_bytes(value):
            raise LexiconValidationError(f'not a valid {_BYTES_KEY} object')
    elif TYPE_KEY in value:
        type_name = value[TYPE_KEY]
        if not isinstance(type_name, str) or not type_name:
            raise LexiconValidationError('expected a non-empty string', TYPE_KEY)
        if type_name == _BLOB_TYPE:
            _check_blob(value)


def _is_json_link(value: t.Dict[object, object]) -> bool:
    return len(value) == 1 and _is_cid_string(value[_LINK_KEY])


def _is_cid_string(value: object) -> bool:
    if not isinstance(value, str):
        return False

    try:
        CID(value)
    except ValueError:
        return False

    return True


def _is_json_bytes(value: t.Dict[object, object]) -> bool:
    encoded = value[_BYTES_KEY]
    if len(value) != 1 or not isinstance(encoded, str):
        return False

    match = _BASE64_REGEX.fullmatch(encoded)
    # one digit left over holds less than a byte
    return match is not None and len(match.group('digits')) % 4 != 1


def _check_blob(value: t.Dict[object, object]) -> None:
    if value.keys() != _BLOB_KEYS:
        raise LexiconValidationError('a blob must have exactly $type, mimeType, size and ref')

    mime_type, size = value['mimeType'], value['size']
    if not isinstance(mime_type, str) or '/' not in mime_type:
        raise LexiconValidationError('expected a MIME type', 'mimeType')
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise LexiconValidationError('expected a non-negative integer', 'size')
    if not is_link(value['ref']):
        raise LexiconValidationError('expected a CID link', 'ref')


def is_link(value: object) -> bool:
    return isinstance(value, CID) or (isinstance(value, dict) and _LINK_KEY in value)


def is_blob(value: object) -> te.TypeGuard[t.Dict[str, t.Any]]:
    return isinstance(value, dict) and value.get(TYPE_KEY) == _BLOB_TYPE


def is_legacy_blob(value: object) -> te.TypeGuard[t.Dict[str, t.Any]]:
    """Whether the value is a blob as written before blobs had a type and a size."""
    if not isinstance(value, dict) or value.keys() != _LEGACY_BLOB_KEYS:
        return False

    cid: object = value['cid']
    mime_type: object = value['mimeType']
    return isinstance(mime_type, str) and '/' in mime_type and _is_cid_string(cid)


def is_object(value: object) -> te.TypeGuard[t.Dict[str, t.Any]]:
    """Whether the value is a plain object, not the JSON form of another type."""
    return isinstance(value, dict) and _LINK_KEY not in value and _BYTES_KEY not in value and not is_blob(value)


def is_array(value: object) -> te.TypeGuard[t.List[t.Any]]:
    return isinstance(value, list)


def get_bytes_length(value: object) -> t.Optional[int]:
    """Get the number of bytes in raw or JSON bytes, :obj:`None` if the value is neither."""
    if isinstance(value, bytes):
        return len(value)

    encoded = value.get(_BYTES_KEY) if isinstance(value, dict) else None
    if not isinstance(encoded, str):
        return None

    return len(encoded.rstrip('=')) * 3 // 4
