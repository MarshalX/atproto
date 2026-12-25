"""Typed parameters out of a query string."""

import re
import typing as t
from dataclasses import dataclass
from urllib.parse import parse_qsl

import typing_extensions as te

from atproto_lexicon import models
from atproto_lexicon.exceptions import LexiconValidationError

MIN_INTEGER: t.Final = -(2**63)
MAX_INTEGER: t.Final = 2**63 - 1

PARAMS_PATH: t.Final = 'params'

_INTEGER_REGEX: t.Final = re.compile(r'-?[0-9]{1,19}')
_MALFORMED_PERCENT_REGEX: t.Final = re.compile(r'%(?![0-9A-Fa-f]{2})')
_BOOLEANS: t.Final[t.Dict[str, bool]] = {'true': True, 'false': False}

ParamKind: te.TypeAlias = te.Literal['boolean', 'integer', 'string']
ParamScalar: te.TypeAlias = t.Union[bool, int, str]
ParamValue: te.TypeAlias = t.Union[ParamScalar, t.List[ParamScalar]]


@dataclass(frozen=True)
class ParamType:
    """Type of a query parameter.

    Attributes:
        kind: Lexicon type of the value, or of each item of an array.
        is_array: Whether the parameter can be repeated.
    """

    kind: ParamKind
    is_array: bool = False


def get_param_types(parameters: t.Optional[models.LexXrpcParameters]) -> t.Dict[str, ParamType]:
    """Get the type of every parameter that a method declares."""
    if parameters is None:
        return {}

    return {name: _get_param_type(definition) for name, definition in parameters.properties.items()}


def _get_param_type(
    definition: t.Union[models.LexBoolean, models.LexInteger, models.LexString, models.LexArray],
) -> ParamType:
    if not isinstance(definition, models.LexArray):
        return ParamType(definition.type)

    items = definition.items
    if not isinstance(items, (models.LexBoolean, models.LexInteger, models.LexString)):
        raise TypeError('Items of array parameters must be boolean, integer or string')

    return ParamType(items.type, is_array=True)


def parse_query(query: str, types: t.Mapping[str, ParamType]) -> t.Dict[str, ParamValue]:
    """Convert a query string to typed parameters.

    Undeclared parameters are ignored, and one with an empty value counts as absent.
    Constraints, required parameters and defaults are not looked at.

    Args:
        query: Query string without the leading question mark.
        types: Declared parameters by name.

    Returns:
        :obj:`dict`: Values by parameter name.

    Raises:
        :class:`LexiconValidationError`: A value is not of the declared type, a parameter that is not an array
            is repeated, or the query string is malformed.
    """
    if not query.isascii() or _MALFORMED_PERCENT_REGEX.search(query):
        raise LexiconValidationError('query string is not percent-encoded correctly', PARAMS_PATH)

    try:
        pairs = parse_qsl(query, errors='strict')
    except UnicodeDecodeError as e:
        raise LexiconValidationError('query string is not valid UTF-8', PARAMS_PATH) from e

    params: t.Dict[str, ParamValue] = {}
    for name, text in pairs:
        param_type = types.get(name)
        if param_type is None:
            continue

        try:
            _add_value(params, name, _parse_scalar(text, param_type.kind), is_array=param_type.is_array)
        except LexiconValidationError as e:
            e.add_parent(name)
            e.add_parent(PARAMS_PATH)
            raise

    return params


def _add_value(params: t.Dict[str, ParamValue], name: str, value: ParamScalar, *, is_array: bool) -> None:
    current = params.get(name)

    if isinstance(current, list):
        current.append(value)
    elif current is not None:
        raise LexiconValidationError('must not be repeated')
    else:
        params[name] = [value] if is_array else value


def _parse_scalar(text: str, kind: ParamKind) -> ParamScalar:
    if kind == 'boolean':
        return _parse_boolean(text)
    if kind == 'integer':
        return _parse_integer(text)

    return text


def _parse_boolean(text: str) -> bool:
    value = _BOOLEANS.get(text)
    if value is None:
        raise LexiconValidationError('expected true or false')

    return value


def _parse_integer(text: str) -> int:
    if not _INTEGER_REGEX.fullmatch(text):
        raise LexiconValidationError('expected an integer')

    value = int(text)
    if not MIN_INTEGER <= value <= MAX_INTEGER:
        raise LexiconValidationError('integer does not fit in 64 bits')

    return value
