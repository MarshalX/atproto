"""Query string to typed parameters."""

import typing as t
from collections import abc

import typing_extensions as te
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_lexicon.params import ParamKind, ParamType, parse_query
from pydantic import BaseModel

from atproto_server._validation import validate_model
from atproto_server.exceptions import InvalidRequestError

# `bool` goes first because it is a subclass of `int`
_KIND_BY_TYPE: t.Final[t.Tuple[t.Tuple[type, ParamKind], ...]] = (
    (bool, 'boolean'),
    (int, 'integer'),
    (str, 'string'),
)


class ParamsParser:
    """Parses parameters of one method.

    Args:
        model: Model of the parameters, if the method has any.
    """

    def __init__(self, model: t.Optional[t.Type[BaseModel]]) -> None:
        self._model = model
        self._types = {} if model is None else _get_param_types(model)

    def parse(self, query: str, max_length: int) -> t.Optional[BaseModel]:
        """Parse a raw query string.

        Raises:
            :class:`InvalidRequestError`: The parameters do not match the lexicon.
        """
        if len(query) > max_length:
            raise InvalidRequestError('Query string is too long', status=414)
        if self._model is None:
            return None

        try:
            values = parse_query(query, self._types)
        except LexiconValidationError as e:
            raise InvalidRequestError(f'Invalid {e}') from None

        return validate_model(self._model, values, 'params')


def _get_param_types(model: t.Type[BaseModel]) -> t.Dict[str, ParamType]:
    model.model_rebuild()
    return {field.alias or name: _get_param_type(field.annotation) for name, field in model.model_fields.items()}


def _get_param_type(annotation: object) -> ParamType:
    origin = te.get_origin(annotation)

    if origin is te.Annotated:
        return _get_param_type(te.get_args(annotation)[0])
    if origin in (list, abc.Sequence):
        return ParamType(_get_param_type(te.get_args(annotation)[0]).kind, is_array=True)
    if origin in (te.Literal, t.Literal):
        return ParamType(_get_kind(type(te.get_args(annotation)[0])))
    if origin is not None:
        variants = [variant for variant in te.get_args(annotation) if variant is not type(None)]
        return _get_param_type(variants[0])

    return ParamType(_get_kind(annotation))


def _get_kind(annotation: object) -> ParamKind:
    if isinstance(annotation, te.TypeAliasType):
        return _get_param_type(annotation.__value__).kind

    for param_type, kind in _KIND_BY_TYPE:
        if isinstance(annotation, type) and issubclass(annotation, param_type):
            return kind

    raise TypeError(f'Unsupported type of a parameter: {annotation!r}')
