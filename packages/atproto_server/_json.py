"""JSON of untrusted requests."""

import json
import math
import re
import typing as t
from decimal import Decimal, InvalidOperation

from atproto_server.exceptions import InvalidRequestError

_MIN_INTEGER: t.Final = -(2**63)
_MAX_INTEGER: t.Final = 2**63 - 1
_MAX_INTEGER_DIGITS: t.Final = 20

_STRING_REGEX: t.Final = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"?', re.DOTALL)
_BRACKET_REGEX: t.Final = re.compile(r'[\[\]{}]')
_EMPTY_CONTAINER_REGEX: t.Final = re.compile(r'[\[{]\s*[\]}]')
_SURROGATE_ESCAPE_REGEX: t.Final = re.compile(r'\\u[dD][89a-fA-F]')


class _InvalidJsonError(ValueError): ...


def parse_json_object(data: bytes, max_depth: int, max_values: int) -> t.Dict[str, t.Any]:
    """Parse the JSON object that a request carries.

    Args:
        data: JSON in UTF-8.
        max_depth: How deep arrays and objects may be nested.
        max_values: How many values there may be, arrays and objects included.

    Raises:
        :class:`InvalidRequestError`: The data is not an object of the AT Protocol data model.
    """
    problem = 'Request body must be a JSON object'
    try:
        value = _parse(data, max_depth, max_values)
        if isinstance(value, dict):
            return t.cast('t.Dict[str, t.Any]', value)
    except _InvalidJsonError as e:
        problem = str(e)
    except UnicodeError:
        problem = 'Request body is not valid UTF-8'
    except (ValueError, RecursionError):
        problem = 'Request body is not valid JSON'

    raise InvalidRequestError(problem)


def _parse(data: bytes, max_depth: int, max_values: int) -> object:
    text = data.decode('utf-8')
    _check_shape(text, max_depth, max_values)

    value: object = _decoder.decode(text)
    if _SURROGATE_ESCAPE_REGEX.search(text):
        json.dumps(value, ensure_ascii=False).encode('utf-8')

    return value


def _check_shape(text: str, max_depth: int, max_values: int) -> None:
    """Refuse a text that would become a huge structure, before anything is built."""
    brackets = text.count('[') + text.count('{')
    if brackets <= max_depth and brackets + text.count(',') < max_values:
        return

    skeleton = _STRING_REGEX.sub('s', text)
    if _count_values(skeleton) > max_values:
        raise _InvalidJsonError('Request body has too many values')
    if _is_nested_deeper(skeleton, max_depth):
        raise _InvalidJsonError('Request body is nested too deeply')


def _count_values(skeleton: str) -> int:
    # a comma and the opening of a container that is not empty each lead to one more value
    containers = skeleton.count('[') + skeleton.count('{')
    empty_containers = sum(1 for _ in _EMPTY_CONTAINER_REGEX.finditer(skeleton))

    return 1 + skeleton.count(',') + containers - empty_containers


def _is_nested_deeper(skeleton: str, max_depth: int) -> bool:
    depth = 0
    for match in _BRACKET_REGEX.finditer(skeleton):
        if match.group() in '[{':
            depth += 1
            if depth > max_depth:
                return True
        else:
            depth -= 1

    return False


def _build_object(pairs: t.List[t.Tuple[str, t.Any]]) -> t.Dict[str, t.Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise _InvalidJsonError('Request body has a repeated key')

    return value


def _parse_integer(text: str) -> int:
    if len(text) <= _MAX_INTEGER_DIGITS:
        value = int(text)
        if _MIN_INTEGER <= value <= _MAX_INTEGER:
            return value

    raise _InvalidJsonError('Request body has an integer that does not fit in 64 bits')


def _parse_float(text: str) -> t.Union[int, float]:
    value = float(text)
    if not math.isfinite(value):
        raise _InvalidJsonError('Request body has a number that is too large')

    # the exponent of a zero may be huge, and Decimal would expand it
    if not value and not text.lower().partition('e')[0].strip('-0.'):
        return 0
    if not value.is_integer():
        return value

    # JSON does not tell 1.0 from 1, and a float may be rounded to a whole number
    try:
        exact = Decimal(text)
    except InvalidOperation:
        return value
    if _MIN_INTEGER <= exact <= _MAX_INTEGER and exact == exact.to_integral_value():
        return int(exact)

    return value


def _refuse_constant(name: str) -> t.NoReturn:
    raise _InvalidJsonError(f'Request body has {name}, which is not JSON')


_decoder: t.Final = json.JSONDecoder(
    object_pairs_hook=_build_object,
    parse_int=_parse_integer,
    parse_float=_parse_float,
    parse_constant=_refuse_constant,
)
