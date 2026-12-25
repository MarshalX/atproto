import random
import typing as t

from atproto_lexicon import models
from atproto_lexicon.refs import _split_ref

_CID = 'bafyreiclp443lavogvhj3d2ob2cxbfuscni2k5jk7bebjzg7khl3esabwq'
_MAX_DEPTH = 4

_FORMAT_SAMPLES = {
    'at-identifier': ['did:plc:z72i7hdynmk6r22z27h6tvur', 'alice.example.com'],
    'at-uri': ['at://alice.example.com/com.example.thing/3jxtb5w2hkt2m', 'at://did:plc:z72i7hdynmk6r22z27h6tvur'],
    'cid': [_CID],
    'datetime': ['2024-11-24T06:02:00Z', '2024-11-24T06:02:00.123456+02:00'],
    'did': ['did:plc:z72i7hdynmk6r22z27h6tvur', 'did:web:example.com'],
    'handle': ['alice.example.com'],
    'language': ['en', 'pt-BR'],
    'nsid': ['com.example.thing'],
    'record-key': ['self', '3jxtb5w2hkt2m'],
    'space-ref': ['at:space/did:plc:z72i7hdynmk6r22z27h6tvur/com.example.group/default'],
    'tid': ['3jxtb5w2hkt2m'],
    'uri': ['https://example.com/path'],
}
_TEXTS = ['', 'a', 'plain text', 'é' * 40, '👩‍👩‍👦‍👦' * 12, 'x' * 70, 'long text ' * 400]
_JUNK: t.List[object] = [
    None,
    True,
    0,
    -1,
    10**6,
    '',
    'not a valid format',
    'é' * 200,
    'x' * 4000,
    [],
    [1],
    ['x'] * 200,
    {},
    {'$type': 'com.example.unknown'},
]


class SampleFactory:
    """Makes data that follows lexicon definitions, though not all of their constraints."""

    def __init__(self, documents: t.Iterable[models.LexiconDoc], seed: int) -> None:
        self._documents = {document.id: document for document in documents}
        self._random = random.Random(seed)  # noqa: S311

    def make(self, doc_id: str, definition: models.LexBase, depth: int = 0) -> t.Any:
        if isinstance(definition, models.LexRecord):
            return {'$type': doc_id, **self.make(doc_id, definition.record)}
        if isinstance(definition, models.LexObject):
            return self._make_object(doc_id, definition, depth)
        if isinstance(definition, models.LexArray):
            return self._make_array(doc_id, definition, depth)
        if isinstance(definition, models.LexRef):
            return self._make_ref(doc_id, definition.ref, depth)
        if isinstance(definition, models.LexRefUnion):
            return self._make_union(doc_id, definition, depth)

        return self._make_leaf(definition)

    def break_one_value(self, data: t.Any) -> t.Any:
        """Copy the data with one random value replaced or removed."""
        if not data or self._random.random() < 0.2:
            return self._random.choice(_JUNK)
        if isinstance(data, list):
            return self._break_item(t.cast('t.List[t.Any]', data))
        if isinstance(data, dict):
            return self._break_property(t.cast('t.Dict[str, t.Any]', data))

        return self._random.choice(_JUNK)

    def _break_item(self, data: t.List[t.Any]) -> t.List[t.Any]:
        index = self._random.randrange(len(data))
        return [*data[:index], self.break_one_value(data[index]), *data[index + 1 :]]

    def _break_property(self, data: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
        name = self._random.choice(sorted(data))
        if self._random.random() < 0.2:
            return {key: value for key, value in data.items() if key != name}

        return {**data, name: self.break_one_value(data[name])}

    def _make_object(self, doc_id: str, definition: models.LexObject, depth: int) -> t.Dict[str, t.Any]:
        required = definition.required or []
        nullable = definition.nullable or []

        data = {}
        for name, prop in definition.properties.items():
            if name not in required and (depth >= _MAX_DEPTH or self._random.random() < 0.4):
                continue

            is_null = name in nullable and self._random.random() < 0.3
            data[name] = None if is_null else self.make(doc_id, prop, depth + 1)

        return data

    def _make_array(self, doc_id: str, definition: models.LexArray, depth: int) -> t.List[t.Any]:
        minimum = definition.min_length or 0
        length = minimum if depth >= _MAX_DEPTH else minimum + self._random.randrange(3)
        return [self.make(doc_id, definition.items, depth + 1) for _ in range(length)]

    def _make_ref(self, doc_id: str, ref: str, depth: int) -> t.Any:
        nsid, name = _split_ref(doc_id, ref)
        definition = self._documents[nsid].defs[name]
        if isinstance(definition, models.LexToken):
            return nsid if name == 'main' else f'{nsid}#{name}'

        return self.make(nsid, definition, depth)

    def _make_union(self, doc_id: str, definition: models.LexRefUnion, depth: int) -> t.Dict[str, t.Any]:
        if not definition.closed and self._random.random() < 0.2:
            return {'$type': 'com.example.unknown', 'value': 1}
        if not definition.refs:
            return {'$type': 'com.example.unknown'}

        ref = self._random.choice(definition.refs)
        nsid, name = _split_ref(doc_id, ref)
        return {**self._make_ref(doc_id, ref, depth), '$type': nsid if name == 'main' else f'{nsid}#{name}'}

    def _make_leaf(self, definition: models.LexBase) -> t.Any:
        if isinstance(definition, models.LexString):
            return self._make_string(definition)
        if isinstance(definition, models.LexInteger):
            return self._make_integer(definition)
        if isinstance(definition, models.LexBoolean):
            return definition.const if definition.const is not None else self._random.choice([True, False])
        if isinstance(definition, models.LexBytes):
            return self._random.choice([b'abc', {'$bytes': 'YWJj'}])
        if isinstance(definition, models.LexCidLink):
            return {'$link': _CID}
        if isinstance(definition, models.LexBlob):
            return {'$type': 'blob', 'mimeType': 'image/png', 'size': 1000, 'ref': {'$link': _CID}}

        return {'anything': [1, 'two', None]}

    def _make_string(self, definition: models.LexString) -> str:
        if definition.const is not None:
            return definition.const
        if definition.format is not None:
            return self._random.choice(_FORMAT_SAMPLES[definition.format])

        return self._random.choice(definition.enum or [*(definition.known_values or []), *_TEXTS])

    def _make_integer(self, definition: models.LexInteger) -> int:
        if definition.const is not None:
            return definition.const
        if definition.enum:
            return self._random.choice(definition.enum)

        minimum = definition.minimum if definition.minimum is not None else 0
        return minimum + self._random.randrange(3)
