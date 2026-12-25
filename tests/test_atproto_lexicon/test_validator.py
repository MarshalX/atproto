import contextlib
import pickle
import sys
import types
import typing as t

import pytest
import typing_extensions as te
from atproto_core.cbor import decode_dag, encode_dag
from atproto_core.cid import CID
from atproto_lexicon import _data_model, models
from atproto_lexicon.exceptions import LexiconCompilationError, LexiconNotFoundError, LexiconValidationError
from atproto_lexicon.models import LexiconDoc
from atproto_lexicon.parser import lexicon_parse
from atproto_lexicon.validator import LexiconValidator

_CID = 'bafyreiclp443lavogvhj3d2ob2cxbfuscni2k5jk7bebjzg7khl3esabwq'
_LINK = {'$link': _CID}
_BLOB = {'$type': 'blob', 'mimeType': 'image/png', 'size': 10, 'ref': _LINK}

_Object = t.Dict[str, t.Any]


def _doc(defs: _Object, nsid: str = 'com.example.thing') -> LexiconDoc:
    return lexicon_parse({'lexicon': 1, 'id': nsid, 'defs': defs})


def _record_doc(
    properties: _Object, *, key: str = 'any', defs: t.Optional[_Object] = None, **extra: t.Any
) -> LexiconDoc:
    record = {'type': 'object', 'properties': properties, **extra}
    return _doc({'main': {'type': 'record', 'key': key, 'record': record}, **(defs or {})})


def _check(definition: _Object, value: object, defs: t.Optional[_Object] = None) -> None:
    validator = LexiconValidator([_record_doc({'value': definition}, defs=defs)])
    validator.validate_record({'$type': 'com.example.thing', 'value': value})


def _get_error(definition: _Object, value: object, defs: t.Optional[_Object] = None) -> str:
    with pytest.raises(LexiconValidationError) as error:
        _check(definition, value, defs)

    return str(error.value)


_DEFS: _Object = {
    'a': {'type': 'object', 'required': ['x'], 'properties': {'x': {'type': 'integer'}}},
    'b': {'type': 'object', 'properties': {}},
    'token': {'type': 'token'},
}
_OPEN_UNION = {'type': 'union', 'refs': ['#a', '#b']}
_CLOSED_UNION = {**_OPEN_UNION, 'closed': True}
_BLOB_TYPE = {'type': 'blob', 'accept': ['image/*', 'video/mp4'], 'maxSize': 10}


@pytest.mark.parametrize(
    ('definition', 'value'),
    [
        ({'type': 'string', 'maxLength': 4}, 'éé'),
        ({'type': 'string', 'maxGraphemes': 1}, '👩‍👩‍👦‍👦'),
        ({'type': 'string', 'minGraphemes': 2}, 'ab'),
        ({'type': 'string', 'knownValues': ['a']}, 'b'),
        ({'type': 'string', 'format': 'com.example.new-format'}, 'anything'),
        ({'type': 'integer'}, 2**63 - 1),
        ({'type': 'boolean', 'const': False}, False),
        ({'type': 'bytes', 'maxLength': 3}, {'$bytes': 'YWJj'}),
        ({'type': 'bytes', 'minLength': 1, 'maxLength': 1}, {'$bytes': 'YQ'}),
        ({'type': 'bytes', 'minLength': 1, 'maxLength': 1}, {'$bytes': 'YQ=='}),
        ({'type': 'bytes', 'maxLength': 3}, b'abc'),
        ({'type': 'cid-link'}, _LINK),
        ({'type': 'cid-link'}, CID(_CID)),
        (_BLOB_TYPE, _BLOB),
        (_BLOB_TYPE, {**_BLOB, 'ref': CID(_CID), 'mimeType': 'video/mp4'}),
        ({'type': 'blob', 'accept': ['*/*']}, {**_BLOB, 'mimeType': 'text/plain'}),
        ({'type': 'unknown'}, {'nested': [None, True, b'raw', _LINK, _BLOB]}),
        ({'type': 'ref', 'ref': '#token'}, 'com.example.thing#token'),
        ({'type': 'ref', 'ref': '#a'}, {'x': 1, 'undeclared': 'property'}),
        ({'type': 'ref', 'ref': '#a'}, {'$type': 'com.example.thing#a', 'x': 1}),
        (_OPEN_UNION, {'$type': 'com.example.thing#a', 'x': 1}),
        (_OPEN_UNION, {'$type': 'com.example.other'}),
        (_CLOSED_UNION, {'$type': 'com.example.thing#b'}),
    ],
)
def test_valid_value(definition: _Object, value: object) -> None:
    _check(definition, value, _DEFS)


@pytest.mark.parametrize(
    ('definition', 'value', 'message'),
    [
        ({'type': 'string', 'maxLength': 3}, 'éé', 'record/value: longer than 3 bytes'),
        ({'type': 'string', 'maxGraphemes': 1000}, 'x' * 1001, 'record/value: longer than 1000 graphemes'),
        ({'type': 'string', 'minGraphemes': 2}, '👩‍👩‍👦‍👦', 'record/value: shorter than 2 graphemes'),
        ({'type': 'string', 'minGraphemes': 2, 'maxGraphemes': 9}, 'a', 'record/value: shorter than 2 graphemes'),
        ({'type': 'string', 'enum': ['a']}, 'b', 'record/value: not one of the allowed values'),
        ({'type': 'string', 'const': 'a'}, 'b', 'record/value: not one of the allowed values'),
        ({'type': 'string', 'format': 'did'}, 'x', 'record/value: not a valid did'),
        ({'type': 'string'}, '\ud800', 'record/value: not valid Unicode text'),
        ({'type': 'string', 'maxGraphemes': 1}, 'a\ud800b', 'record/value: not valid Unicode text'),
        ({'type': 'string'}, None, 'record/value: expected a string'),
        ({'type': 'integer'}, True, 'record/value: expected an integer'),
        ({'type': 'integer'}, 1.0, 'record/value: floats are not allowed'),
        ({'type': 'integer'}, 2**63, 'record/value: integer does not fit in 64 bits'),
        ({'type': 'integer', 'minimum': 1}, 0, 'record/value: less than 1'),
        ({'type': 'integer', 'enum': [1]}, 2, 'record/value: not one of the allowed values'),
        ({'type': 'boolean'}, 1, 'record/value: expected a boolean'),
        ({'type': 'boolean', 'const': True}, False, 'record/value: not one of the allowed values'),
        ({'type': 'bytes', 'maxLength': 2}, b'abc', 'record/value: longer than 2 bytes'),
        ({'type': 'bytes'}, {'$bytes': 'a'}, 'record/value: not a valid $bytes object'),
        ({'type': 'bytes'}, {'$bytes': 'YWJj', 'x': 1}, 'record/value: not a valid $bytes object'),
        ({'type': 'cid-link'}, _CID, 'record/value: expected a CID link'),
        ({'type': 'cid-link'}, {'$link': 'x'}, 'record/value: not a valid $link object'),
        (_BLOB_TYPE, {'cid': _CID, 'mimeType': 'image/png'}, 'record/value: expected a blob'),
        (_BLOB_TYPE, {**_BLOB, 'size': 11}, 'record/value/size: larger than 10 bytes'),
        (_BLOB_TYPE, {**_BLOB, 'size': -1}, 'record/value/size: expected a non-negative integer'),
        (_BLOB_TYPE, {**_BLOB, 'ref': _CID}, 'record/value/ref: expected a CID link'),
        (_BLOB_TYPE, {**_BLOB, 'mimeType': 'text/plain'}, 'record/value/mimeType: not one of the accepted MIME types'),
        (
            _BLOB_TYPE,
            {**_BLOB, 'extra': 1},
            'record/value: a blob must have exactly $type, mimeType, size and ref',
        ),
        ({'type': 'unknown'}, 'text', 'record/value: expected an object'),
        ({'type': 'unknown'}, _LINK, 'record/value: expected an object'),
        ({'type': 'unknown'}, _BLOB, 'record/value: expected an object'),
        ({'type': 'unknown'}, {'a': [{'b': 0.5}]}, 'record/value/a[0]/b: floats are not allowed'),
        ({'type': 'unknown'}, {'a': {1, 2}}, 'record/value/a: not a type of the data model'),
        ({'type': 'unknown'}, {1: 'a'}, 'record/value: property names must be strings'),
        ({'type': 'unknown'}, {'$type': ''}, 'record/value/$type: expected a non-empty string'),
        ({'type': 'ref', 'ref': '#token'}, 'b', 'record/value: expected the token com.example.thing#token'),
        ({'type': 'ref', 'ref': '#a'}, {}, 'record/value/x: required property is missing'),
        (
            {'type': 'ref', 'ref': '#a'},
            {'$type': 'com.example.thing#b', 'x': 1},
            'record/value/$type: expected com.example.thing#a',
        ),
        (_OPEN_UNION, {'x': 1}, 'record/value/$type: required property is missing'),
        (_OPEN_UNION, {'$type': 'com.example.thing#a'}, 'record/value/x: required property is missing'),
        (_OPEN_UNION, _BLOB, 'record/value: expected an object'),
        (_CLOSED_UNION, {'$type': 'com.example.other'}, 'record/value/$type: not one of the allowed types'),
        (
            {'type': 'array', 'maxLength': 1, 'items': {'type': 'integer'}},
            [1, 2],
            'record/value: longer than 1 items',
        ),
        ({'type': 'array', 'items': {'type': 'integer'}}, (1, 2), 'record/value: not a type of the data model'),
        ({'type': 'array', 'items': {'type': 'integer'}}, [1, 'a'], 'record/value[1]: expected an integer'),
    ],
)
def test_invalid_value(definition: _Object, value: object, message: str) -> None:
    assert _get_error(definition, value, _DEFS) == message


def test_nullable_property() -> None:
    validator = LexiconValidator([_record_doc({'a': {'type': 'string'}}, required=['a'], nullable=['a'])])

    validator.validate_record({'$type': 'com.example.thing', 'a': None})
    with pytest.raises(LexiconValidationError, match='record/a: required property is missing'):
        validator.validate_record({'$type': 'com.example.thing'})


def test_required_property_with_default_may_be_absent() -> None:
    validator = LexiconValidator([_record_doc({'a': {'type': 'integer', 'default': 0}}, required=['a'])])

    validator.validate_record({'$type': 'com.example.thing'})


def test_error_has_parts_and_survives_pickling() -> None:
    error = LexiconValidationError('expected a string', 'record/text')
    restored = pickle.loads(pickle.dumps(error))  # noqa: S301

    assert (restored.reason, restored.path) == ('expected a string', 'record/text')
    assert str(restored) == 'record/text: expected a string'


def test_error_does_not_repeat_the_data() -> None:
    secret = 'secret' * 1000
    values: t.List[t.Any] = [
        {secret: 0.5},
        {'$type': secret},
        {'$type': 'blob', secret: 1},
        {'$link': secret},
        {'$bytes': secret + '!'},
        {'line\nbreak': 0.5},
    ]
    for value in values:
        message = _get_error(_CLOSED_UNION, value, _DEFS)
        assert len(message) < 200
        assert '\n' not in message


def test_record_from_cbor() -> None:
    properties = {'link': {'type': 'cid-link'}, 'raw': {'type': 'bytes'}, 'blob': {'type': 'blob'}}
    record = {
        '$type': 'com.example.thing',
        'link': CID(_CID),
        'raw': b'abc',
        'blob': {**_BLOB, 'ref': CID(_CID)},
    }

    LexiconValidator([_record_doc(properties)]).validate_record(decode_dag(encode_dag(record)))


def _check_with_legacy_blobs(value: object) -> None:
    validator = LexiconValidator([_record_doc({'value': _BLOB_TYPE})], allow_legacy_blobs=True)
    validator.validate_record({'$type': 'com.example.thing', 'value': value})


@pytest.mark.parametrize('value', [_BLOB, {'cid': _CID, 'mimeType': 'image/png'}])
def test_legacy_blob_is_accepted_on_request(value: object) -> None:
    _check_with_legacy_blobs(value)


@pytest.mark.parametrize(
    ('value', 'error'),
    [
        ({'cid': _CID, 'mimeType': 'text/plain'}, 'record/value/mimeType: not one of the accepted MIME types'),
        ({'cid': 'x', 'mimeType': 'image/png'}, 'record/value: expected a blob'),
        ({'cid': _LINK, 'mimeType': 'image/png'}, 'record/value: expected a blob'),
        ({'cid': _CID, 'mimeType': ''}, 'record/value: expected a blob'),
        ({'cid': _CID, 'mimeType': 1}, 'record/value: expected a blob'),
        ({'cid': _CID}, 'record/value: expected a blob'),
        ({'cid': _CID, 'mimeType': 'image/png', 'size': 1}, 'record/value: expected a blob'),
        ({**_BLOB, 'size': 11}, 'record/value/size: larger than 10 bytes'),
    ],
)
def test_malformed_legacy_blob(value: object, error: str) -> None:
    with pytest.raises(LexiconValidationError) as info:
        _check_with_legacy_blobs(value)

    assert str(info.value) == error


@pytest.mark.parametrize('record', [None, 'text', [], {}, {'$type': 1}])
def test_record_without_type(record: object) -> None:
    with pytest.raises(LexiconValidationError, match=r'^record: expected an object with a string \$type$'):
        LexiconValidator([]).validate_record(record)


def test_unknown_lexicon() -> None:
    query = _doc({'main': {'type': 'query'}}, 'com.example.query')
    validator = LexiconValidator([_record_doc({}), query])

    with pytest.raises(LexiconNotFoundError):
        validator.validate_record({'$type': 'com.example.other'})
    with pytest.raises(LexiconNotFoundError):
        validator.validate_record({'$type': 'com.example.query'})
    with pytest.raises(LexiconNotFoundError):
        validator.validate_params('com.example.thing', {})


@pytest.mark.parametrize(
    ('key', 'valid', 'invalid'),
    [
        ('any', 'some-key', 'a/b'),
        ('any', 'x' * 512, '..'),
        ('tid', '3jxtb5w2hkt2m', 'self'),
        ('nsid', 'com.example.thing', 'self'),
        ('literal:self', 'self', 'other'),
    ],
)
def test_record_key(key: str, valid: str, invalid: str) -> None:
    validator = LexiconValidator([_record_doc({}, key=key)])
    record = {'$type': 'com.example.thing'}

    validator.validate_record(record)
    validator.validate_record(record, rkey=valid)
    with pytest.raises(LexiconValidationError, match=r'^rkey: '):
        validator.validate_record(record, rkey=invalid)


@pytest.mark.parametrize('ref', ['#missing', 'com.example.other', 'com.example.query', 'com.example.thing#missing'])
def test_unresolved_reference(ref: str) -> None:
    query = _doc({'main': {'type': 'query'}}, 'com.example.query')

    with pytest.raises(LexiconCompilationError, match=r'used by com\.example\.thing'):
        LexiconValidator([_record_doc({'a': {'type': 'ref', 'ref': ref}}), query])
    with pytest.raises(LexiconCompilationError, match=r'used by com\.example\.thing'):
        LexiconValidator([_record_doc({'a': {'type': 'union', 'refs': [ref]}}), query])


def test_deeply_nested_definition() -> None:
    definition: _Object = {'type': 'object', 'properties': {}}
    # pydantic refuses about 100 levels by itself on Windows
    for _ in range(40):
        definition = {'type': 'object', 'properties': {'a': {'type': 'array', 'items': definition}}}

    with pytest.raises(LexiconCompilationError, match='deeper than 64 levels'):
        LexiconValidator([_doc({'main': definition})])


def test_repeated_document() -> None:
    with pytest.raises(LexiconCompilationError):
        LexiconValidator([_record_doc({}), _record_doc({})])


_TREE_DEFS: _Object = {
    'node': {
        'type': 'object',
        'properties': {
            'child': {'type': 'ref', 'ref': '#node'},
            'children': {'type': 'array', 'items': {'type': 'union', 'refs': ['#node']}},
        },
    }
}
_NODE = {'type': 'ref', 'ref': '#node'}


def _nest(levels: int) -> _Object:
    node: _Object = {'$type': 'com.example.thing#node'}
    for _ in range(levels):
        node = {'$type': 'com.example.thing#node', 'children': [node]}
    return node


def test_recursive_schema() -> None:
    _check(_NODE, _nest(60), _TREE_DEFS)

    assert _get_error(_NODE, {'child': {'child': {'child': 1}}}, _TREE_DEFS) == (
        'record/value/child/child/child: expected an object'
    )


@pytest.mark.parametrize('definition', [_NODE, {'type': 'unknown'}])
def test_deep_data(definition: _Object) -> None:
    assert _get_error(definition, _nest(20_000), _TREE_DEFS).endswith('nested deeper than 128 levels')


def test_data_that_contains_itself() -> None:
    node: _Object = {}
    node['child'] = node

    assert _get_error(_NODE, node, _TREE_DEFS).endswith('nested deeper than 128 levels')


def test_too_many_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_data_model, 'MAX_NODES', 100)

    _check({'type': 'unknown'}, {'a': [[]] * 90})
    assert _get_error({'type': 'unknown'}, {'a': [[]] * 200}) == 'record/value/a: more than 100 values'
    assert _get_error({'type': 'unknown'}, {'a': [[]] * 60, 'b': [[]] * 60}) == 'record/value: more than 100 values'


_SCHEMA = {'type': 'object', 'required': ['id'], 'properties': {'id': {'type': 'integer'}}}
_JSON_BODY = {'encoding': 'application/json', 'schema': _SCHEMA}
_RAW_BODY = {'encoding': '*/*'}


@pytest.fixture
def methods() -> LexiconValidator:
    parameters = {
        'type': 'params',
        'required': ['q'],
        'properties': {
            'q': {'type': 'string'},
            'limit': {'type': 'integer', 'default': 50, 'minimum': 1, 'maximum': 100},
            'reverse': {'type': 'boolean', 'default': False},
            'tags': {'type': 'array', 'items': {'type': 'string', 'maxLength': 3}},
            'cursor': {'type': 'string'},
        },
    }
    message = {'schema': {'type': 'union', 'refs': ['#event']}}
    return LexiconValidator(
        [
            _doc({'main': {'type': 'query', 'parameters': parameters, 'output': _JSON_BODY}}, 'com.example.search'),
            _doc({'main': {'type': 'procedure', 'input': _JSON_BODY}}, 'com.example.create'),
            _doc({'main': {'type': 'procedure', 'input': _RAW_BODY, 'output': _RAW_BODY}}, 'com.example.upload'),
            _doc({'main': {'type': 'subscription', 'message': message}, 'event': _SCHEMA}, 'com.example.subscribe'),
        ]
    )


def test_parse_params(methods: LexiconValidator) -> None:
    assert methods.parse_params('com.example.search', 'q=cats&tags=a&tags=b&other=1') == {
        'q': 'cats',
        'limit': 50,
        'reverse': False,
        'tags': ['a', 'b'],
    }
    assert methods.parse_params('com.example.search', 'q=1&limit=7&reverse=true') == {
        'q': '1',
        'limit': 7,
        'reverse': True,
    }
    assert methods.parse_params('com.example.create', 'q=cats') == {}


@pytest.mark.parametrize(
    ('query', 'message'),
    [
        ('', 'params/q: required property is missing'),
        ('q=a&limit=0', 'params/limit: less than 1'),
        ('q=a&limit=x', 'params/limit: expected an integer'),
        ('q=a&tags=long', 'params/tags[0]: longer than 3 bytes'),
    ],
)
def test_parse_params_rejects(methods: LexiconValidator, query: str, message: str) -> None:
    with pytest.raises(LexiconValidationError) as error:
        methods.parse_params('com.example.search', query)

    assert str(error.value) == message


def test_validate_params(methods: LexiconValidator) -> None:
    methods.validate_params('com.example.search', {'q': 'cats', 'limit': 5})
    with pytest.raises(LexiconValidationError, match='params/limit: expected an integer'):
        methods.validate_params('com.example.search', {'q': 'cats', 'limit': '5'})


def test_validate_bodies(methods: LexiconValidator) -> None:
    methods.validate_output('com.example.search', {'id': 1})
    methods.validate_input('com.example.create', {'id': 1})
    with pytest.raises(LexiconValidationError, match='output/id: expected an integer'):
        methods.validate_output('com.example.search', {'id': 'x'})
    with pytest.raises(LexiconValidationError, match='input: expected an object'):
        methods.validate_input('com.example.create', None)


def test_raw_body_is_not_looked_at(methods: LexiconValidator) -> None:
    methods.validate_input('com.example.upload', b'raw')
    methods.validate_output('com.example.upload', iter([b'raw']))


def test_undeclared_body(methods: LexiconValidator) -> None:
    methods.validate_input('com.example.search', None)
    methods.validate_output('com.example.create', None)
    with pytest.raises(LexiconValidationError, match='input: not declared by the lexicon'):
        methods.validate_input('com.example.search', {})
    with pytest.raises(LexiconValidationError, match='message: not declared by the lexicon'):
        methods.validate_message('com.example.search', {})


def test_validate_message(methods: LexiconValidator) -> None:
    methods.validate_message('com.example.subscribe', {'$type': 'com.example.subscribe#event', 'id': 1})
    with pytest.raises(LexiconValidationError, match='message/id: required property is missing'):
        methods.validate_message('com.example.subscribe', {'$type': 'com.example.subscribe#event'})


def _count_lines(func: t.Callable[[], object]) -> int:
    """Count the lines of Python that a call runs."""
    lines = 0

    def trace(_: types.FrameType, event: str, __: object) -> t.Any:
        nonlocal lines
        lines += event == 'line'
        return trace

    previous = sys.gettrace()
    sys.settrace(trace)
    try:
        func()
    finally:
        sys.settrace(previous)

    return lines


def _names(count: int) -> t.List[str]:
    return [f'p{index}' for index in range(count)]


def _properties(count: int) -> _Object:
    return {name: {'type': 'boolean'} for name in _names(count)}


_LARGE_DEFINITIONS: t.Dict[str, t.Tuple[t.Callable[[int], _Object], object]] = {
    'properties': (lambda count: {'type': 'object', 'properties': _properties(count)}, {'p1': True}),
    'required': (
        lambda count: {'type': 'object', 'properties': _properties(count), 'required': _names(count)},
        {'p0': True, 'p1': True},
    ),
    'nullable': (
        lambda count: {'type': 'object', 'properties': _properties(count), 'nullable': _names(count)},
        {'p1': None},
    ),
    'accept': (lambda count: {'type': 'blob', 'accept': [f'{name}/*' for name in _names(count)]}, _BLOB),
    'enum': (lambda count: {'type': 'string', 'enum': _names(count)}, 'p1'),
    'known values': (lambda count: {'type': 'string', 'knownValues': _names(count)}, 'other'),
    'union': (lambda count: {'type': 'union', 'refs': [f'#{name}' for name in _names(count)]}, {'$type': 'other'}),
}


@pytest.mark.parametrize('name', _LARGE_DEFINITIONS)
def test_work_does_not_depend_on_the_size_of_the_lexicon(name: str) -> None:
    create, value = _LARGE_DEFINITIONS[name]

    def count_work(size: int) -> int:
        defs = {name: {'type': 'token'} for name in _names(size)}
        validator = LexiconValidator([_record_doc({'value': create(size)}, defs=defs)])

        def validate() -> None:
            with contextlib.suppress(LexiconValidationError):
                validator.validate_record({'$type': 'com.example.thing', 'value': value})

        return _count_lines(validate)

    assert count_work(3) == count_work(300)


class _UnsearchableList(t.List[str]):
    @te.override
    def __contains__(self, _: object) -> bool:
        raise AssertionError('Every property searches the whole list')


def test_lists_of_names_are_not_searched_for_every_property() -> None:
    properties = {name: models.LexBoolean(type='boolean') for name in _names(3)}
    record = models.LexObject.model_construct(
        type='object', properties=properties, required=_UnsearchableList(['p0']), nullable=_UnsearchableList(['p1'])
    )
    document = _record_doc({})
    document.defs['main'] = models.LexRecord.model_construct(type='record', key='any', record=record)

    LexiconValidator([document]).validate_record({'$type': 'com.example.thing', 'p0': True, 'p1': None})


@pytest.mark.parametrize('order', [('b', 'a'), ('a', 'b')])
def test_error_of_a_record_with_several_faults(order: t.Tuple[str, str]) -> None:
    properties = {name: {'type': 'integer'} for name in 'abc'}
    validator = LexiconValidator([_record_doc(properties, required=['c'])])
    record = {'$type': 'com.example.thing', **dict.fromkeys(order, 'text')}

    with pytest.raises(LexiconValidationError, match='record/c: required'):
        validator.validate_record(record)
    with pytest.raises(LexiconValidationError, match=f'record/{order[0]}: expected an integer'):
        validator.validate_record({**record, 'c': 1})


@pytest.mark.parametrize(
    ('accept', 'mime_type', 'is_accepted'),
    [
        (['*/*'], 'image/png', True),
        (['text/*', 'image/*'], 'image/png', True),
        (['image/png'], 'image/png', True),
        (['image/png'], 'image/pngx', False),
        (['image/*'], 'imagex/png', False),
        (['image'], 'image/png', False),
        ([], 'image/png', False),
    ],
)
def test_accepted_mime_types(accept: t.List[str], mime_type: str, is_accepted: bool) -> None:
    definition, value = {'type': 'blob', 'accept': accept}, {**_BLOB, 'mimeType': mime_type}

    if is_accepted:
        _check(definition, value)
    else:
        assert _get_error(definition, value) == 'record/value/mimeType: not one of the accepted MIME types'
