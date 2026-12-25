"""Validation of the lexicon constraints that the models do not check by default."""

import typing as t
from functools import cache

import libipld
import typing_extensions as te
from atproto_core._strict_lexicon import OPT_IN_KEY, is_strict_lexicon
from atproto_core.cid import CID
from pydantic import BaseModel, GetCoreSchemaHandler, GetJsonSchemaHandler, ValidationError, ValidationInfo
from pydantic.fields import FieldInfo
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import InitErrorDetails, PydanticCustomError, core_schema

from atproto_client.models.blob_ref import BlobRef, IpldLink

if t.TYPE_CHECKING:
    from pydantic import TypeAdapter

_V = t.TypeVar('_V')
_Loc = t.Tuple[t.Union[int, str], ...]

_STRING_LENGTH_ERROR: t.Final = 'string_length'
_STRING_LENGTH_MESSAGE: t.Final = 'String should have {limits}'
_TOO_SHORT_ERROR_TYPES = frozenset({'string_too_short', 'too_short'})
_MAX_BYTES_PER_CHAR = 4
_CONTAINERS = (BaseModel, list)

_ANY_MIME_TYPE = '*/*'
_ANY_SUBTYPE = '/*'


class _Annotation:
    """Annotation of a type, compared by its attributes."""

    # not dataclasses: creating them takes most of the import time of this module

    @te.override
    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and vars(self) == vars(other)

    @te.override
    def __hash__(self) -> int:
        return hash(tuple(vars(self).values()))

    @te.override
    def __repr__(self) -> str:
        attributes = ', '.join(f'{name}={value!r}' for name, value in vars(self).items())
        return f'{type(self).__name__}({attributes})'


class _Constraint(_Annotation, t.Generic[_V]):
    """Annotation that checks an already parsed value when the caller opts into strict lexicon validation."""

    def check(self, value: _V) -> None:
        """Check the value.

        Raises:
            :class:`pydantic_core.PydanticCustomError`: The value violates the constraint.
        """
        raise NotImplementedError

    def _validate(self, value: t.Optional[_V], info: ValidationInfo) -> t.Optional[_V]:
        if value is not None and is_strict_lexicon(info):
            self.check(value)

        return value

    def __get_pydantic_core_schema__(self, source_type: t.Any, handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        return core_schema.with_info_after_validator_function(self._validate, handler(source_type))


def _describe_range(minimum: t.Optional[int], maximum: t.Optional[int], unit: str) -> str:
    limits = [('at least', minimum), ('at most', maximum)]
    description = ' and '.join(f'{name} {limit}' for name, limit in limits if limit is not None)
    return f'{description} {unit}' if description else ''


def _is_in_range(value: int, minimum: t.Optional[int], maximum: t.Optional[int]) -> bool:
    return (minimum is None or value >= minimum) and (maximum is None or value <= maximum)


class StringLength(_Constraint[str]):
    """Length of a string in UTF-8 bytes and in grapheme clusters."""

    def __init__(
        self,
        min_bytes: t.Optional[int] = None,
        max_bytes: t.Optional[int] = None,
        min_graphemes: t.Optional[int] = None,
        max_graphemes: t.Optional[int] = None,
    ) -> None:
        self.min_bytes = min_bytes
        self.max_bytes = max_bytes
        self.min_graphemes = min_graphemes
        self.max_graphemes = max_graphemes

    @property
    def _limits(self) -> str:
        ranges = [
            _describe_range(self.min_bytes, self.max_bytes, 'bytes'),
            _describe_range(self.min_graphemes, self.max_graphemes, 'graphemes'),
        ]
        return ', '.join(filter(None, ranges))

    def _is_valid(self, value: str) -> bool:
        length = len(value.encode('UTF-8'))
        if not _is_in_range(length, self.min_bytes, self.max_bytes):
            return False

        # a grapheme takes at least one byte, so a string within the limit in bytes is not segmented
        may_exceed = self.max_graphemes is not None and length > self.max_graphemes
        if not may_exceed and self.min_graphemes is None:
            return True

        return _is_in_range(libipld.count_graphemes(value), self.min_graphemes, self.max_graphemes)

    @te.override
    def check(self, value: str) -> None:
        if not self._is_valid(value):
            raise PydanticCustomError(_STRING_LENGTH_ERROR, _STRING_LENGTH_MESSAGE, {'limits': self._limits})

    def _validate_short(
        self, value: t.Any, validator: core_schema.ValidatorFunctionWrapHandler, info: core_schema.ValidationInfo
    ) -> t.Any:
        """Let the byte length decide on a string that the wrapped schema finds too short in characters."""
        try:
            return self._validate(validator(value), info)
        except ValidationError as e:
            is_too_short = all(error['type'] in _TOO_SHORT_ERROR_TYPES for error in e.errors(include_url=False))
            if not is_too_short or not is_strict_lexicon(info):
                raise

        self.check(value)
        return value

    def _get_check_schema(self) -> core_schema.CoreSchema:
        """Build the check of an upper limit. Most strings are short, so they pass in a native validator."""
        limits = [self.max_graphemes, None if self.max_bytes is None else self.max_bytes // _MAX_BYTES_PER_CHAR]
        safe_length = min(limit for limit in limits if limit is not None)

        return core_schema.union_schema(
            [
                core_schema.str_schema(max_length=safe_length),
                core_schema.with_info_after_validator_function(self._validate, core_schema.any_schema()),
            ],
            mode='left_to_right',
            custom_error_type=_STRING_LENGTH_ERROR,
            custom_error_message=_STRING_LENGTH_MESSAGE,
            custom_error_context={'limits': self._limits},
        )

    @te.override
    def __get_pydantic_core_schema__(self, source_type: t.Any, handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        if self.min_bytes is not None:
            return core_schema.with_info_wrap_validator_function(self._validate_short, handler(source_type))
        if self.min_graphemes is not None:
            return super().__get_pydantic_core_schema__(source_type, handler)

        return core_schema.chain_schema([handler(source_type), self._get_check_schema()])

    def __get_pydantic_json_schema__(
        self, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        # the last step, which describes the dumped value otherwise, is only the check
        return handler(core_schema.chain_schema(schema['steps'][:1]) if schema['type'] == 'chain' else schema)


class StringFormat(_Constraint[str]):
    """Format of a string whose known values make up its type."""

    def __init__(self, format: t.Any) -> None:
        self.format = format

    @te.override
    def check(self, value: str) -> None:
        _get_format_adapter(self.format).validate_python(value, context={OPT_IN_KEY: True})


@cache
def _get_format_adapter(string_format: t.Any) -> 'TypeAdapter[str]':
    # only strict validation uses it, so clients do not pay for the import
    from pydantic import TypeAdapter

    return TypeAdapter(string_format)


class BytesLength(_Constraint[bytes]):
    """Length of a byte string."""

    def __init__(self, min_length: t.Optional[int] = None, max_length: t.Optional[int] = None) -> None:
        self.min_length = min_length
        self.max_length = max_length

    @te.override
    def check(self, value: bytes) -> None:
        if not _is_in_range(len(value), self.min_length, self.max_length):
            limits = _describe_range(self.min_length, self.max_length, 'bytes')
            raise PydanticCustomError('bytes_length', 'Bytes should have {limits}', {'limits': limits})


class OneOf(_Constraint[int]):
    """Closed set of the values of an integer or a boolean."""

    def __init__(self, values: t.Tuple[int, ...]) -> None:
        self.values = values

    @te.override
    def check(self, value: int) -> None:
        # `True` equals 1 but is another value of the data model
        if not any(value == item and type(value) is type(item) for item in self.values):
            values = ', '.join(map(repr, self.values))
            raise PydanticCustomError('one_of', 'Input should be one of {values}', {'values': values})

    @te.override
    def __get_pydantic_core_schema__(self, source_type: t.Any, handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
        # a literal type turns `True` into 1, so the check comes first
        return core_schema.with_info_before_validator_function(self._validate, handler(source_type))


def _is_accepted(mime_type: str, pattern: str) -> bool:
    if pattern == _ANY_MIME_TYPE:
        return True
    if pattern.endswith(_ANY_SUBTYPE):
        return mime_type.startswith(pattern[:-1])

    return mime_type == pattern


def _is_link(ref: object) -> bool:
    if isinstance(ref, CID):
        return True

    try:
        return isinstance(ref, IpldLink) and bool(CID(ref.link))
    except ValueError:
        return False


class Blob(_Constraint[BlobRef]):
    """MIME types and size of a blob."""

    def __init__(self, accept: t.Optional[t.Tuple[str, ...]] = None, max_size: t.Optional[int] = None) -> None:
        self.accept = accept
        self.max_size = max_size

    @te.override
    def check(self, value: BlobRef) -> None:
        if 'py_type' not in value.model_fields_set:
            raise PydanticCustomError('blob_not_typed', "Blob should have the '$type' field")
        if value.model_extra or (isinstance(value.ref, IpldLink) and value.ref.model_extra):
            raise PydanticCustomError('blob_extra_fields', 'Blob should have no other fields')
        if value.size < 0:
            raise PydanticCustomError('blob_size', 'Blob should not have a negative size')
        if not _is_link(value.ref):
            raise PydanticCustomError('blob_ref', 'Blob should have a link to a CID')
        if '/' not in value.mime_type:
            raise PydanticCustomError('blob_mime_type', 'Blob should have a MIME type')
        if self.accept is not None and not any(_is_accepted(value.mime_type, pattern) for pattern in self.accept):
            accept = ', '.join(self.accept)
            raise PydanticCustomError('blob_mime_type', 'Blob should have a MIME type of {accept}', {'accept': accept})
        if self.max_size is not None and value.size > self.max_size:
            raise PydanticCustomError(
                'blob_too_large', 'Blob should have at most {limit} bytes', {'limit': self.max_size}
            )


class Nullable(_Annotation):
    """Annotation of a field that accepts an explicit ``null``."""

    def __init__(self, required: bool = False) -> None:
        self.required = required  #: Whether the field must be present, even if it is ``null``.


def get_nullable(field: FieldInfo) -> t.Optional[Nullable]:
    """Get the annotation of a nullable field. :obj:`None` for any other field."""
    return next((item for item in field.metadata if isinstance(item, Nullable)), None)


class _Field(t.NamedTuple):
    name: str
    property_name: str
    nullable: t.Optional[Nullable]


@cache
def _get_fields(model: t.Type[BaseModel]) -> t.Tuple[_Field, ...]:
    return tuple(
        _Field(name, field.validation_alias if isinstance(field.validation_alias, str) else name, get_nullable(field))
        for name, field in model.model_fields.items()
    )


def _collect_null_errors(value: object, loc: _Loc, errors: t.List[InitErrorDetails]) -> None:
    if isinstance(value, list):
        items: t.List[object] = value
        for index, item in enumerate(items):
            _collect_null_errors(item, (*loc, index), errors)

    if not isinstance(value, BaseModel):
        return

    fields_set = value.__pydantic_fields_set__
    for name, property_name, nullable in _get_fields(type(value)):
        field_value: object = getattr(value, name)
        if isinstance(field_value, _CONTAINERS):
            _collect_null_errors(field_value, (*loc, property_name), errors)
        elif field_value is not None:
            continue
        elif name in fields_set and nullable is None:
            error = PydanticCustomError('null_not_allowed', 'Input should not be null')
            errors.append({'type': error, 'loc': (*loc, property_name), 'input': None, 'ctx': {}})
        elif name not in fields_set and nullable is not None and nullable.required:
            errors.append({'type': 'missing', 'loc': (*loc, property_name), 'input': value, 'ctx': {}})


def _collect_name_errors(value: object, source: object, loc: _Loc, errors: t.List[InitErrorDetails]) -> None:
    if isinstance(value, list) and isinstance(source, (list, tuple)):
        pairs = zip(t.cast('t.List[object]', value), t.cast('t.Sequence[object]', source))
        for index, (item, source_item) in enumerate(pairs):
            _collect_name_errors(item, source_item, (*loc, index), errors)

    if not isinstance(value, BaseModel) or not isinstance(source, dict):
        return

    data = t.cast('t.Dict[str, object]', source)
    for name, property_name, _ in _get_fields(type(value)):
        if name != property_name and name in data:
            error = PydanticCustomError('python_name', "Property should be named '{name}'", {'name': property_name})
            errors.append({'type': error, 'loc': (*loc, name), 'input': data[name], 'ctx': {}})

        field_value: object = getattr(value, name)
        if isinstance(field_value, _CONTAINERS):
            _collect_name_errors(field_value, data.get(property_name), (*loc, property_name), errors)


def _raise_errors(model: BaseModel, errors: t.List[InitErrorDetails]) -> None:
    if errors:
        raise ValidationError.from_exception_data(type(model).__name__, errors)


def check_nulls(model: BaseModel) -> None:
    """Check that only nullable fields are ``null``, and that the required ones among them are present.

    Strict validation of parameters, bodies and records runs it. A definition validated on its own needs a call.

    Args:
        model: Model to check, together with the models inside it.

    Raises:
        :class:`pydantic.ValidationError`: A field violates the lexicon.
    """
    errors: t.List[InitErrorDetails] = []
    _collect_null_errors(model, (), errors)
    _raise_errors(model, errors)


def check_names(model: BaseModel, source: object) -> None:
    """Check that the source of a model has the names of the lexicon and not those of Python.

    Strict validation of parameters, bodies and records runs it. A definition validated on its own needs a call.

    Args:
        model: Model to check, together with the models inside it.
        source: Value that the model was validated from.

    Raises:
        :class:`pydantic.ValidationError`: A property has the name of a Python attribute.
    """
    errors: t.List[InitErrorDetails] = []
    _collect_name_errors(model, source, (), errors)
    _raise_errors(model, errors)
