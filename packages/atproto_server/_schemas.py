"""JSON Schema of the generated models, in the form that lexicons describe."""

import re
import typing as t

import annotated_types
import typing_extensions as te
from atproto_client.models import blob_ref, strict_lexicon, string_formats
from atproto_client.models.dot_dict import DotDict
from atproto_client.models.unknown_union import UnknownRecordFallback
from atproto_core.cid import CID
from pydantic import BaseModel
from pydantic.fields import FieldInfo

JsonSchema: te.TypeAlias = t.Dict[str, t.Any]

_REF_PREFIX: t.Final = '#/components/schemas/'
_DESCRIPTION_REGEX: t.Final = re.compile(r'[\w ]+ model for :obj:`[^`]+`\. (?P<text>.+)', re.DOTALL)

_FORMATS: t.Final[t.Dict[str, str]] = {
    'AtUri': 'at-uri',
    'Cid': 'cid',
    'DateTime': 'date-time',
    'Did': 'did',
    'Handle': 'handle',
    'Language': 'language',
    'Nsid': 'nsid',
    'RecordKey': 'record-key',
    'SpaceRef': 'space-ref',
    'Tid': 'tid',
    'Uri': 'uri',
    'AtIdentifier': 'at-identifier',
}
_SCALARS: t.Final[t.Dict[object, str]] = {str: 'string', int: 'integer', bool: 'boolean'}

LINK: t.Final[JsonSchema] = {
    'type': 'object',
    'properties': {'$link': {'type': 'string', 'format': 'cid'}},
    'required': ['$link'],
}
BYTES: t.Final[JsonSchema] = {
    'type': 'object',
    'properties': {'$bytes': {'type': 'string', 'contentEncoding': 'base64'}},
    'required': ['$bytes'],
}
BLOB: t.Final[JsonSchema] = {
    'type': 'object',
    'properties': {
        '$type': {'type': 'string', 'const': 'blob'},
        'ref': LINK,
        'mimeType': {'type': 'string'},
        'size': {'type': 'integer'},
    },
    'required': ['$type', 'ref', 'mimeType', 'size'],
}
TYPED_OBJECT: t.Final[JsonSchema] = {
    'type': 'object',
    'properties': {'$type': {'type': 'string'}},
    'required': ['$type'],
}


class SchemaBuilder:
    """Converts models and collects those that others refer to."""

    def __init__(self) -> None:
        self.components: t.Dict[str, JsonSchema] = {}
        self._references: t.Dict[t.Type[BaseModel], JsonSchema] = {}
        #: References to definitions of lexicons without models, by name and content.
        self.lexicon_references: t.Dict[t.Tuple[str, str], JsonSchema] = {}

    def refer(self, model: t.Type[BaseModel], name: t.Optional[str] = None) -> JsonSchema:
        """Get a reference to a model.

        Args:
            model: Model to describe.
            name: Name of the component when the model has no ``$type``.
        """
        if model not in self._references:
            component, self._references[model] = self.reserve(_get_type_name(model) or name or model.__name__)
            component.update(self._describe_model(model))

        return self._references[model]

    def describe_params(self, model: t.Type[BaseModel]) -> t.List[JsonSchema]:
        """Describe every parameter in the query string."""
        described = self._describe_model(model)
        required = described.get('required', [])
        return [
            {'name': name, 'in': 'query', 'required': name in required, 'schema': schema}
            for name, schema in described['properties'].items()
        ]

    def reserve(self, name: str) -> t.Tuple[JsonSchema, JsonSchema]:
        """Add an empty component, under another name if this one is taken.

        Returns:
            The component to fill in, and a reference to it.
        """
        candidate, number = name, 2
        while candidate in self.components:
            candidate, number = f'{name}_{number}', number + 1

        self.components[candidate] = {}
        return self.components[candidate], {'$ref': f'{_REF_PREFIX}{candidate}'}

    def _describe_model(self, model: t.Type[BaseModel]) -> JsonSchema:
        model.model_rebuild()
        schema: JsonSchema = {'type': 'object', 'properties': {}}
        description = _DESCRIPTION_REGEX.fullmatch(model.__doc__ or '')
        if description:
            schema['description'] = description['text']

        required: t.List[str] = []
        for name, field in model.model_fields.items():
            alias = field.validation_alias if isinstance(field.validation_alias, str) else name
            schema['properties'][alias] = self._describe_field(field)
            nullable = _find(field.metadata, strict_lexicon.Nullable)
            if field.is_required() or (nullable is not None and nullable.required):
                required.append(alias)

        if required:
            schema['required'] = required

        return schema

    def _describe_field(self, field: FieldInfo) -> JsonSchema:
        schema = self._describe_type(field.annotation, field.metadata)
        if _find(field.metadata, strict_lexicon.Nullable) is not None:
            schema = {'anyOf': [schema, {'type': 'null'}]}
        if not field.is_required() and field.default is not None and 'const' not in schema:
            schema['default'] = field.default

        return schema

    def _describe_type(self, annotation: object, metadata: t.Sequence[object] = ()) -> JsonSchema:
        origin = te.get_origin(annotation)
        arguments = te.get_args(annotation)

        if origin is te.Annotated:
            return self._describe_type(arguments[0], [*arguments[1:], *metadata])
        if UnknownRecordFallback in metadata:
            return {'type': 'object'}
        if origin is t.Union:
            return self._describe_union([item for item in arguments if item is not type(None)], metadata)
        if origin in (te.Literal, t.Literal):
            return _describe_literal(arguments)
        if origin is list:
            schema = {'type': 'array', 'items': self._describe_type(arguments[0])}
            return {**schema, **_describe_length(metadata, 'minItems', 'maxItems')}
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            return dict(BLOB) if issubclass(annotation, blob_ref.BlobRef) else self.refer(annotation)

        return _describe_scalar(annotation, metadata)

    def _describe_union(self, variants: t.Sequence[object], metadata: t.Sequence[object]) -> JsonSchema:
        if len(variants) == 1:
            return self._describe_type(variants[0], metadata)

        schemas = [self._describe_member(item, metadata) for item in variants]
        flat = [inner for schema in schemas for inner in (schema['anyOf'] if set(schema) == {'anyOf'} else [schema])]
        return {'anyOf': flat}

    def _describe_member(self, variant: object, metadata: t.Sequence[object]) -> JsonSchema:
        if variant is DotDict or DotDict in te.get_args(variant):
            return TYPED_OBJECT

        schema = self._describe_type(variant, metadata)
        type_name = _get_type(variant) if isinstance(variant, type) and issubclass(variant, BaseModel) else None
        return schema if type_name is None else require_type(schema, type_name)


def require_type(schema: JsonSchema, type_name: str) -> JsonSchema:
    """Describe a member of a union, which must tell its ``$type``."""
    return {'allOf': [schema, {'properties': {'$type': {'const': type_name}}, 'required': ['$type']}]}


def _get_type(model: t.Type[BaseModel]) -> t.Optional[str]:
    """Get the ``$type`` of a model, such as ``app.bsky.feed.defs#postView``."""
    field = model.model_fields.get('py_type')
    return field.default if field is not None and isinstance(field.default, str) else None


def _get_type_name(model: t.Type[BaseModel]) -> t.Optional[str]:
    """Get the name of a definition, such as ``app.bsky.feed.defs.postView``."""
    type_name = _get_type(model)
    return None if type_name is None else type_name.replace('#', '.')


def _describe_literal(values: t.Sequence[t.Any]) -> JsonSchema:
    schema: JsonSchema = {'type': _SCALARS[type(values[0])]}
    return {**schema, 'const': values[0]} if len(values) == 1 else {**schema, 'enum': list(values)}


def _describe_scalar(annotation: object, metadata: t.Sequence[object]) -> JsonSchema:
    if isinstance(annotation, te.TypeAliasType):
        return _describe_format(annotation)
    if annotation is CID:
        return dict(LINK)
    if annotation is bytes:
        return dict(BYTES)
    if annotation is DotDict:
        return {'type': 'object'}
    if annotation not in _SCALARS:
        return {}

    schema: JsonSchema = {'type': _SCALARS[annotation]}
    if annotation is str:
        return {**schema, **_describe_length(metadata, 'minLength', 'maxLength')}

    minimum, maximum = _find(metadata, annotated_types.Ge), _find(metadata, annotated_types.Le)
    one_of = _find(metadata, strict_lexicon.OneOf)
    if minimum is not None:
        schema['minimum'] = minimum.ge
    if maximum is not None:
        schema['maximum'] = maximum.le
    if one_of is not None:
        schema['enum'] = list(one_of.values)

    return schema


def _describe_format(alias: te.TypeAliasType) -> JsonSchema:
    if getattr(string_formats, alias.__name__, None) is alias and alias.__name__ in _FORMATS:
        return {'type': 'string', 'format': _FORMATS[alias.__name__]}

    return {'type': 'string'}


def _describe_length(metadata: t.Sequence[object], minimum_name: str, maximum_name: str) -> JsonSchema:
    schema: JsonSchema = {}
    minimum, maximum = _find(metadata, annotated_types.MinLen), _find(metadata, annotated_types.MaxLen)
    if minimum is not None:
        schema[minimum_name] = minimum.min_length
    if maximum is not None:
        schema[maximum_name] = maximum.max_length

    limits = _find(metadata, strict_lexicon.StringLength)
    if limits is not None:
        schema['description'] = f'Length: {limits._limits}'

    return schema


_MetadataT = t.TypeVar('_MetadataT')


def _find(metadata: t.Sequence[object], kind: t.Type[_MetadataT]) -> t.Optional[_MetadataT]:
    return next((item for item in metadata if isinstance(item, kind)), None)
