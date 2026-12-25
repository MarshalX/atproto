import typing as t

from atproto_client.models.base import RootModelBase
from atproto_client.models.strict_lexicon import check_names, check_nulls
from atproto_lexicon._data_model import check_data
from atproto_lexicon.exceptions import LexiconValidationError
from pydantic import BaseModel, ValidationError

from atproto_server._json import parse_json_object
from atproto_server.exceptions import InvalidRequestError

if t.TYPE_CHECKING:
    from atproto_server.routing import Limits

STRICT_CONTEXT: t.Final[t.Mapping[str, bool]] = {'strict_string_format': True, 'strict_lexicon': True}

_MAX_PROBLEMS: t.Final = 5
_MAX_DESCRIBED_PROBLEMS: t.Final = 1_000
_MAX_LOCATION_LENGTH: t.Final = 200

# messages of these errors quote the value, and those of `value_error` may do it after a colon
_QUOTING_ERROR_TYPES: t.Final = frozenset({'union_tag_invalid', 'assertion_error'})

_ModelT = t.TypeVar('_ModelT', bound=BaseModel)


def parse_body(model: t.Type[_ModelT], data: bytes, limits: 'Limits') -> _ModelT:
    """Parse a JSON body and validate it against the data model and its lexicon.

    Raises:
        :class:`InvalidRequestError`: The body is not valid.
    """
    value = parse_json_object(data or b'{}', limits.json_depth, limits.json_values)
    try:
        check_data(value)
    except LexiconValidationError as e:
        e.add_parent('body')
        raise InvalidRequestError(f'Invalid {e}') from None

    return validate_model(model, value, 'body')


def validate_model(model: t.Type[_ModelT], value: object, location: str) -> _ModelT:
    """Validate a value from a request against its lexicon.

    Args:
        model: Generated model.
        value: Decoded JSON or parameters.
        location: Name of the part of the request, for the error.

    Raises:
        :class:`InvalidRequestError`: The value is not valid. The message names the fields and never their values.
    """
    try:
        return validate_strictly(model, value)
    except ValidationError as e:
        problems = describe_problems(e, location)

    raise InvalidRequestError(f'Invalid {problems}')


def validate_strictly(model: t.Type[_ModelT], value: object) -> _ModelT:
    """Validate a value against everything that its lexicon says.

    Raises:
        :class:`pydantic.ValidationError`: The value is not valid.
    """
    result = model.model_validate(value, context=dict(STRICT_CONTEXT))
    # a body that refers to a definition has a model that leaves these checks to its parent
    if not isinstance(result, RootModelBase):
        check_names(result, value)
        check_nulls(result)

    return result


def describe_problems(error: ValidationError, location: str) -> str:
    """Summarize a validation error without the rejected values."""
    # there is no way to get only the first ones, and each costs time and memory
    if error.error_count() > _MAX_DESCRIBED_PROBLEMS:
        return f'{location}: {error.error_count()} problems'

    problems = error.errors(include_url=False, include_context=False, include_input=False)
    lines = [
        f'{_join_location(location, problem["loc"])}: {_get_reason(problem["type"], problem["msg"])}'
        for problem in problems[:_MAX_PROBLEMS]
    ]
    if len(problems) > _MAX_PROBLEMS:
        lines.append(f'and {len(problems) - _MAX_PROBLEMS} more')

    return '; '.join(lines)


def _join_location(root: str, location: t.Tuple[t.Union[int, str], ...]) -> str:
    path = '/'.join([root, *map(str, location)])
    return path[:_MAX_LOCATION_LENGTH].encode('utf-8', 'replace').decode('utf-8')


def _get_reason(error_type: str, message: str) -> str:
    if error_type in _QUOTING_ERROR_TYPES:
        return 'Unexpected value'
    if error_type == 'value_error':
        return message.replace('Value error, ', '', 1).partition(':')[0]

    return message
