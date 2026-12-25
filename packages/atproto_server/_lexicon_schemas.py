"""JSON Schema of lexicons that have no generated models."""

import json
import typing as t

from atproto_lexicon import models

from atproto_server._schemas import BLOB, BYTES, LINK, TYPED_OBJECT, JsonSchema, SchemaBuilder, require_type

_MAIN: t.Final = 'main'
_MAX_BYTES_PER_CHARACTER: t.Final = 4
_FORMATS: t.Final[t.Dict[str, str]] = {'datetime': 'date-time'}


class LexiconSchemas:
    """Converts definitions of lexicons, and adds those that they refer to to the components of a builder."""

    def __init__(self, documents: t.Mapping[str, models.LexiconDoc], builder: SchemaBuilder) -> None:
        self._documents = documents
        self._builder = builder
        self._references: t.Dict[str, JsonSchema] = {}

    def describe_params(self, params: models.LexXrpcParameters) -> t.List[JsonSchema]:
        """Describe every parameter in the query string."""
        required = params.required or []
        return [
            {'name': name, 'in': 'query', 'required': name in required, 'schema': self.describe(definition, '')}
            for name, definition in params.properties.items()
        ]

    def describe(self, definition: object, nsid: str) -> JsonSchema:
        """Describe a definition.

        Args:
            definition: Part of a lexicon.
            nsid: Lexicon that has it, for references inside of it.
        """
        schema = self._describe_type(definition, nsid)
        description = '\n\n'.join(
            filter(None, [getattr(definition, 'description', None), _describe_limits(definition)])
        )
        return {'description': description, **schema} if description else schema

    def refer(self, ref: str, nsid: str) -> JsonSchema:
        """Get a reference to a definition, such as ``com.example.defs#note`` or ``#note``."""
        document_id, name = _split_ref(ref, nsid)
        key = f'{document_id}#{name}'
        if key not in self._references:
            self._references[key] = self._add(document_id, name)

        return self._references[key]

    def _add(self, document_id: str, name: str) -> JsonSchema:
        """Add a definition, unless another method has added an equal one."""
        shared = self._builder.lexicon_references
        key = (f'{document_id}#{name}', self._get_content(document_id, name))
        if key not in shared:
            component, shared[key] = self._builder.reserve(document_id if name == _MAIN else f'{document_id}.{name}')
            component.update(self.describe(self._documents[document_id].defs[name], document_id))

        return shared[key]

    def _get_content(self, document_id: str, name: str) -> str:
        """Get the text of a definition and of everything that it refers to."""
        found: t.Dict[str, object] = {}
        waiting = [(document_id, name)]
        while waiting:
            document_id, name = waiting.pop()
            key = f'{document_id}#{name}'
            if key not in found:
                found[key] = self._documents[document_id].defs[name].model_dump(mode='json')
                waiting.extend(_split_ref(ref, document_id) for ref in _find_refs(found[key]))

        return json.dumps(found, sort_keys=True)

    def refer_typed(self, ref: str, nsid: str) -> JsonSchema:
        """Get a reference to a member of a union, whose ``$type`` is required."""
        type_name = f'{nsid}{ref}' if ref.startswith('#') else ref
        type_name = type_name[: -len(_MAIN) - 1] if type_name.endswith(f'#{_MAIN}') else type_name
        return require_type(self.refer(ref, nsid), type_name)

    def _describe_type(self, definition: object, nsid: str) -> JsonSchema:
        if isinstance(definition, models.LexObject):
            return self._describe_object(definition, nsid)
        if isinstance(definition, models.LexRecord):
            return self._describe_object(definition.record, nsid)
        if isinstance(definition, models.LexArray):
            items = self.describe(definition.items, nsid)
            limits = {'minItems': definition.min_length, 'maxItems': definition.max_length}
            return {'type': 'array', 'items': items, **_drop_missing(limits)}
        if isinstance(definition, models.LexRef):
            return self.refer(definition.ref, nsid)
        if isinstance(definition, models.LexRefUnion):
            members = [self.refer_typed(ref, nsid) for ref in definition.refs]
            return {'anyOf': members if definition.closed else [*members, TYPED_OBJECT]}

        return _describe_scalar(definition)

    def _describe_object(self, definition: models.LexObject, nsid: str) -> JsonSchema:
        nullable = definition.nullable or []
        properties = {name: self.describe(item, nsid) for name, item in definition.properties.items()}
        schema: JsonSchema = {
            'type': 'object',
            'properties': {
                name: {'anyOf': [item, {'type': 'null'}]} if name in nullable else item
                for name, item in properties.items()
            },
        }
        return {**schema, 'required': definition.required} if definition.required else schema


def _split_ref(ref: str, nsid: str) -> t.Tuple[str, str]:
    document_id, _, name = ref.partition('#')
    return document_id or nsid, name or _MAIN


def _find_refs(definition: object) -> t.Iterator[str]:
    """Find the references anywhere in a dumped definition."""
    if isinstance(definition, list):
        for item in t.cast('t.List[object]', definition):
            yield from _find_refs(item)
    if not isinstance(definition, dict):
        return

    values = t.cast('t.Dict[str, t.Any]', definition)
    if values.get('type') == 'ref':
        yield values['ref']
    elif values.get('type') == 'union':
        yield from values['refs']
    else:
        yield from _find_refs(list(values.values()))


def _describe_scalar(definition: object) -> JsonSchema:
    if isinstance(definition, models.LexString):
        return _describe_string(definition)
    if isinstance(definition, models.LexInteger):
        names = ('minimum', 'maximum', 'enum', 'const', 'default')
        return {'type': 'integer', **_drop_missing({name: getattr(definition, name) for name in names})}
    if isinstance(definition, models.LexBoolean):
        return {'type': 'boolean', **_drop_missing({'const': definition.const, 'default': definition.default})}
    if isinstance(definition, models.LexToken):
        return {'type': 'string'}
    if isinstance(definition, models.LexBytes):
        return dict(BYTES)
    if isinstance(definition, models.LexCidLink):
        return dict(LINK)
    if isinstance(definition, models.LexBlob):
        return _describe_blob(definition)

    return {'type': 'object'}


def _describe_string(definition: models.LexString) -> JsonSchema:
    # lexicons count bytes and JSON Schema characters, so the shortest text has a quarter of the bytes
    shortest = None if definition.min_length is None else -(-definition.min_length // _MAX_BYTES_PER_CHARACTER)
    schema = {
        'type': 'string',
        'format': None if definition.format is None else _FORMATS.get(definition.format, definition.format),
        'minLength': shortest,
        'maxLength': definition.max_length,
        'enum': definition.enum,
        'const': definition.const,
        'default': definition.default,
        'examples': definition.known_values,
    }
    return _drop_missing(schema)


def _describe_limits(definition: object) -> t.Optional[str]:
    """Describe the limits that JSON Schema has no keywords for."""
    if isinstance(definition, models.LexBlob):
        return f'Types: {", ".join(definition.accept)}' if definition.accept else None
    if not isinstance(definition, models.LexString):
        return None

    limits = [('at least', definition.min_graphemes), ('at most', definition.max_graphemes)]
    text = ' and '.join(f'{name} {limit}' for name, limit in limits if limit is not None)
    return f'Length: {text} graphemes' if text else None


def _describe_blob(definition: models.LexBlob) -> JsonSchema:
    if definition.max_size is None:
        return dict(BLOB)

    size = {'type': 'integer', 'maximum': definition.max_size}
    return {**BLOB, 'properties': {**BLOB['properties'], 'size': size}}


def _drop_missing(schema: JsonSchema) -> JsonSchema:
    return {name: value for name, value in schema.items() if value is not None}
