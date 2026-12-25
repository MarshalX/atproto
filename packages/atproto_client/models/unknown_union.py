import typing as t

import typing_extensions as te
from atproto_core._strict_lexicon import is_strict_lexicon
from pydantic import BaseModel, Field, GetCoreSchemaHandler, ValidationError
from pydantic_core import PydanticCustomError, core_schema

from atproto_client.models.dot_dict import DotDict, DotDictType

_TAG_ERROR_TYPES = frozenset({'union_tag_invalid', 'union_tag_not_found'})


def _is_unknown_tag_error(exc: ValidationError) -> bool:
    errors = exc.errors()
    return bool(errors) and all(e['type'] in _TAG_ERROR_TYPES and not e['loc'] for e in errors)


class UnknownUnionFallback:
    """Annotation for open ref unions: an unrecognized ``$type`` falls back to :obj:`DotDict`.

    Applied to ``t.Union[<known members>, 'dot_dict.DotDictType']``. Members are discriminated by
    ``py_type`` as usual, so a known type that fails validation still raises. Only a ``$type`` that
    matches no member, or a missing one, degrades to a :obj:`DotDict`. Strict lexicon validation
    requires a ``$type``.
    """

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type: t.Any, handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        members = tuple(arg for arg in t.get_args(source_type) if arg is not DotDictType)
        discriminated = te.Annotated[t.Union[members], Field(discriminator='py_type')]  # pyrefly: ignore[not-a-type]

        def validate(
            value: t.Any, validator: core_schema.ValidatorFunctionWrapHandler, info: core_schema.ValidationInfo
        ) -> t.Any:
            try:
                return validator(value)
            except ValidationError as e:
                if not isinstance(value, (dict, DotDict)) or not _is_unknown_tag_error(e):
                    raise

                unknown = dict(value)
                if is_strict_lexicon(info) and not isinstance(unknown.get('$type'), str):
                    raise

                return DotDict(unknown)

        def serialize(value: t.Any, serializer: core_schema.SerializerFunctionWrapHandler) -> t.Any:
            if isinstance(value, DotDict):
                return value.to_dict()

            return serializer(value)

        return core_schema.with_info_wrap_validator_function(
            validate,
            handler.generate_schema(discriminated),
            serialization=core_schema.wrap_serializer_function_ser_schema(serialize),
        )


_T = t.TypeVar('_T')

#: An open ref union: the described types, plus a :obj:`DotDict` for a ``$type`` released after this SDK.
OpenUnion: te.TypeAlias = te.Annotated[t.Union[_T, DotDictType], UnknownUnionFallback]


def _check_object(value: object) -> None:
    # imports the lexicon parser, which clients do not need
    from atproto_lexicon._data_model import is_object

    if not is_object(value):
        raise PydanticCustomError('object_type', 'Input should be an object')


def _serialize_unknown(value: t.Any, serializer: t.Any, info: t.Any) -> t.Any:
    if isinstance(value, DotDict):
        return value.to_dict()

    if isinstance(value, BaseModel):
        return value.model_dump(
            mode=info.mode,
            by_alias=bool(info.by_alias),
            exclude_none=bool(info.exclude_none),
        )

    return serializer(value)


class UnknownRecordFallback:
    """Annotation for lexicon ``unknown`` fields: any registered record type, else :obj:`DotDict`.

    Record types are looked up in the runtime registry rather than in a union fixed at import time,
    so a record defined by a package generated from custom lexicons is decoded to its own model.
    """

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type: t.Any, handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        from atproto_client.models.record_registry import resolve_record_type

        def validate(
            value: t.Any, validator: core_schema.ValidatorFunctionWrapHandler, info: core_schema.ValidationInfo
        ) -> t.Any:
            data = value
            # a dict is the common case, so it skips the slower ABC checks
            if type(value) is not dict:
                if isinstance(value, BaseModel):
                    return value
                if isinstance(value, DotDict):
                    data = value.to_dict()

            if isinstance(data, dict):
                record_type = data.get('$type')
                model = resolve_record_type(record_type) if isinstance(record_type, str) else None
                if model is not None:
                    try:
                        # skips the model_validate() wrapper, which only forwards the arguments
                        return model.__pydantic_validator__.validate_python(data, context=info.context)
                    except ValidationError:
                        # a record the models know of but cannot describe still degrades to DotDict
                        pass
                elif is_strict_lexicon(info):
                    _check_object(data)

            return validator(value)

        return core_schema.with_info_wrap_validator_function(
            validate,
            handler.generate_schema(DotDictType),
            serialization=core_schema.wrap_serializer_function_ser_schema(_serialize_unknown, info_arg=True),
        )
