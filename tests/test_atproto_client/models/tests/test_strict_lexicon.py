import importlib
import json
import sys
import typing as t
from types import MappingProxyType

import libipld
import pytest
from atproto_client import models as bundled_models
from atproto_client.models.data_model import to_data_model
from atproto_client.models.strict_lexicon import check_names, check_nulls
from atproto_codegen.config import CodegenConfig
from atproto_codegen.models.generator import generate_models
from pydantic import ValidationError

PACKAGE = 'strict_lexicon_pkg'
_CID = 'bafyreiclp443lavogvhj3d2ob2cxbfuscni2k5jk7bebjzg7khl3esabwq'
_STRICT = {'strict_lexicon': True}
_LOOSE_CONTEXTS: t.List[t.Any] = [{'strict_lexicon': False}, {}, {'strict_string_format': False}, 'strict_lexicon']
_FAMILY = '\U0001f468\u200d\U0001f469\u200d\U0001f467'  # one grapheme, 18 bytes
_ACCENT = 'e\u0301'  # one grapheme, 3 bytes

_PROPERTIES: t.Dict[str, t.Dict[str, t.Any]] = {
    'maxBytes': {'type': 'string', 'maxLength': 8},
    'nineBytes': {'type': 'string', 'maxLength': 9},
    'minBytes': {'type': 'string', 'minLength': 4},
    'maxGraphemes': {'type': 'string', 'maxGraphemes': 2},
    'minGraphemes': {'type': 'string', 'minGraphemes': 2},
    'bothLimits': {'type': 'string', 'maxLength': 40, 'maxGraphemes': 2},
    'did': {'type': 'string', 'format': 'did'},
    'knownDid': {'type': 'string', 'format': 'did', 'knownValues': ['did:web:known.example']},
    'known': {'type': 'string', 'knownValues': ['a'], 'maxLength': 4},
    'closedString': {'type': 'string', 'enum': ['a', 'b']},
    'closedAndKnown': {'type': 'string', 'enum': ['a'], 'knownValues': ['b']},
    'constString': {'type': 'string', 'const': 'a'},
    'closedInteger': {'type': 'integer', 'enum': [1, 2]},
    'constInteger': {'type': 'integer', 'const': 1},
    'constBoolean': {'type': 'boolean', 'const': True},
    'image': {'type': 'blob', 'accept': ['image/*', 'video/mp4'], 'maxSize': 100},
    'anyBlob': {'type': 'blob', 'accept': ['*/*']},
    'raw': {'type': 'bytes', 'minLength': 2, 'maxLength': 3},
    'link': {'type': 'cid-link'},
    'items': {'type': 'array', 'maxLength': 2, 'items': {'type': 'string', 'maxLength': 8}},
    'alias': {'type': 'ref', 'ref': '#short'},
    'open': {'type': 'union', 'refs': ['#part']},
    'closed': {'type': 'union', 'closed': True, 'refs': ['#part']},
    'part': {'type': 'ref', 'ref': '#part'},
    'parts': {'type': 'array', 'items': {'type': 'ref', 'ref': '#part'}},
    'nothing': {'type': 'string'},
    'nullableText': {'type': 'string'},
}


def _blob(**overrides: t.Any) -> t.Dict[str, t.Any]:
    return {'$type': 'blob', 'ref': {'$link': _CID}, 'mimeType': 'image/png', 'size': 100, **overrides}


_UNTYPED_BLOB = {key: value for key, value in _blob().items() if key != '$type'}


@pytest.fixture(scope='module')
def models(tmp_path_factory: pytest.TempPathFactory) -> t.Any:
    root = tmp_path_factory.mktemp('strict_lexicon')
    lexicon_dir = root.joinpath('lexicons')
    lexicon_dir.mkdir()
    body = {'type': 'object', 'nullable': ['nullableText'], 'properties': _PROPERTIES}
    lexicon = {
        'lexicon': 1,
        'id': 'xyz.strict.check',
        'defs': {
            'main': {'type': 'procedure', 'input': {'encoding': 'application/json', 'schema': body}},
            'short': {'type': 'string', 'maxLength': 8},
            'part': {
                'type': 'object',
                'required': ['prev'],
                'nullable': ['prev'],
                'properties': {'prev': {'type': 'string'}, 'fileName': {'type': 'string'}},
            },
        },
    }
    lexicon_dir.joinpath('xyz.strict.check.json').write_text(json.dumps(lexicon), encoding='UTF-8')

    generate_models(CodegenConfig(emit_lexicon_dirs=(lexicon_dir,), output_dir=root.joinpath(PACKAGE), package=PACKAGE))

    sys.path.insert(0, str(root))
    return importlib.import_module(f'{PACKAGE}.models')


@pytest.fixture
def segmented(monkeypatch: pytest.MonkeyPatch) -> t.List[str]:
    """Record the texts whose graphemes are counted."""
    calls: t.List[str] = []
    count_graphemes = libipld.count_graphemes

    def record(text: str) -> int:
        calls.append(text)
        return count_graphemes(text)

    monkeypatch.setattr(libipld, 'count_graphemes', record)
    return calls


def _get_errors(model: t.Any, data: t.Any, context: t.Any = None) -> t.List[t.Tuple[str, t.Tuple[t.Any, ...]]]:
    try:
        model.model_validate(data, context=context)
    except ValidationError as e:
        return [(error['type'], error['loc']) for error in e.errors()]

    return []


_ONLY_STRICT: t.List[t.Tuple[str, t.Any, str]] = [
    ('maxBytes', 'é' * 5, 'string_length'),
    ('maxBytes', 'a' * 5 + 'é' * 2, 'string_length'),
    ('nineBytes', '\U0001f600' * 3, 'string_length'),
    ('maxGraphemes', 'abc', 'string_length'),
    ('maxGraphemes', _FAMILY * 3, 'string_length'),
    ('minGraphemes', _FAMILY, 'string_length'),
    ('bothLimits', _FAMILY * 3, 'string_length'),
    ('bothLimits', 'abc', 'string_length'),
    ('did', 'nope', 'value_error'),
    ('knownDid', 'nope', 'value_error'),
    ('known', 'é' * 3, 'string_length'),
    ('closedInteger', 3, 'one_of'),
    ('constBoolean', False, 'one_of'),
    ('image', _blob(size=101), 'blob_too_large'),
    ('image', _blob(mimeType='video/webm'), 'blob_mime_type'),
    ('image', _blob(mimeType='imagepng'), 'blob_mime_type'),
    ('image', _UNTYPED_BLOB, 'blob_not_typed'),
    ('anyBlob', _blob(size=-1), 'blob_size'),
    ('anyBlob', _blob(more=1), 'blob_extra_fields'),
    ('anyBlob', _blob(ref={'$link': _CID, 'more': 1}), 'blob_extra_fields'),
    ('anyBlob', _blob(ref={'$link': 'nope'}), 'blob_ref'),
    ('anyBlob', _blob(ref=_CID), 'blob_ref'),
    ('anyBlob', _blob(mimeType='png'), 'blob_mime_type'),
    ('anyBlob', _UNTYPED_BLOB, 'blob_not_typed'),
    ('raw', b'a', 'bytes_length'),
    ('raw', b'abcd', 'bytes_length'),
    ('alias', 'é' * 5, 'string_length'),
    ('open', {'prev': None}, 'union_tag_not_found'),
    ('open', {'$type': 1}, 'union_tag_invalid'),
    ('nothing', None, 'null_not_allowed'),
]


@pytest.mark.parametrize(('name', 'value', 'error_type'), _ONLY_STRICT)
def test_constraint_that_only_strict_mode_enforces(models: t.Any, name: str, value: t.Any, error_type: str) -> None:
    model = models.XyzStrictCheck.Data

    assert _get_errors(model, {name: value}) == []

    errors = _get_errors(model, {name: value}, _STRICT)
    assert [error[1][0] for error in errors] == [name]
    assert errors[0][0] == error_type


@pytest.mark.parametrize(
    ('name', 'value'),
    [
        ('maxBytes', 'a' * 9),
        ('minBytes', 'abc'),
        ('closedString', 'c'),
        ('closedAndKnown', 'b'),
        ('constString', 'b'),
        ('constInteger', 2),
        ('closed', {'$type': 'com.example.other'}),
        ('items', ['a', 'b', 'c']),
        ('did', 1),
        ('maxGraphemes', 1),
    ],
)
def test_constraint_that_is_always_enforced(models: t.Any, name: str, value: t.Any) -> None:
    model = models.XyzStrictCheck.Data

    assert _get_errors(model, {name: value})
    assert _get_errors(model, {name: value}, _STRICT)


_VALID: t.List[t.Tuple[str, t.Any]] = [
    ('maxBytes', 'é' * 4),
    ('maxBytes', ''),
    ('minBytes', 'abcd'),
    ('maxGraphemes', _FAMILY * 2),
    ('maxGraphemes', _ACCENT * 2),
    ('minGraphemes', _FAMILY * 2),
    ('bothLimits', _FAMILY * 2),
    ('did', 'did:web:example.com'),
    ('knownDid', 'did:web:known.example'),
    ('knownDid', 'did:web:other.example'),
    ('known', 'b'),
    ('closedInteger', 2),
    ('constInteger', 1),
    ('closedAndKnown', 'a'),
    ('link', {'$link': _CID}),
    ('constBoolean', True),
    ('image', _blob()),
    ('image', _blob(mimeType='video/mp4')),
    ('anyBlob', _blob(mimeType='text/plain', size=10**12)),
    ('raw', b'abc'),
    ('items', ['é' * 4]),
    ('open', {'$type': 'com.example.other', 'a': None}),
    ('open', {'$type': 'xyz.strict.check#part', 'prev': None}),
    ('nullableText', None),
]


@pytest.mark.parametrize(('name', 'value'), _VALID)
def test_valid_value(models: t.Any, name: str, value: t.Any) -> None:
    assert _get_errors(models.XyzStrictCheck.Data, {name: value}) == []
    assert _get_errors(models.XyzStrictCheck.Data, {name: value}, _STRICT) == []


def test_boolean_is_not_an_integer(models: t.Any) -> None:
    assert _get_errors(models.XyzStrictCheck.Data, {'constInteger': True}, _STRICT)


def test_minimum_counts_bytes_in_strict_mode_and_characters_otherwise(models: t.Any) -> None:
    model = models.XyzStrictCheck.Data

    assert _get_errors(model, {'minBytes': 'éé'}) == [('string_too_short', ('minBytes',))]
    assert _get_errors(model, {'minBytes': 'éé'}, _STRICT) == []
    assert _get_errors(model, {'minBytes': 'é'}, _STRICT) == [('string_length', ('minBytes',))]


def test_lone_surrogate_is_a_validation_error(models: t.Any) -> None:
    for name in ('maxBytes', 'minBytes', 'maxGraphemes', 'minGraphemes', 'did'):
        errors = _get_errors(models.XyzStrictCheck.Data, {name: '\ud800' * 5}, _STRICT)
        assert [location for _, location in errors] == [(name,)]


@pytest.mark.parametrize('value', [{'$link': _CID}, {'$bytes': 'AAAA'}, _blob()])
def test_unknown_must_be_a_plain_object(value: t.Dict[str, t.Any]) -> None:
    model = bundled_models.ComAtprotoRepoCreateRecord.Data
    data = {'repo': 'did:web:a.example', 'collection': 'com.example.a', 'record': value}

    assert _get_errors(model, data) == []
    assert _get_errors(model, data, _STRICT) == [('object_type', ('record',))]


def test_errors_inside_of_an_array(models: t.Any) -> None:
    errors = _get_errors(models.XyzStrictCheck.Data, {'items': ['a', 'é' * 5]}, _STRICT)

    assert errors == [('string_length', ('items', 1))]


def test_nulls_of_nested_definitions(models: t.Any) -> None:
    data: t.Dict[str, t.Any] = {'part': {'prev': None, 'fileName': None}, 'parts': [{'prev': 'a'}, {}]}

    assert _get_errors(models.XyzStrictCheck.Data, data) == []
    assert _get_errors(models.XyzStrictCheck.Data, data, _STRICT) == [
        ('null_not_allowed', ('part', 'fileName')),
        ('missing', ('parts', 1, 'prev')),
    ]


def test_nulls_of_a_record() -> None:
    data = {'text': 'a', 'createdAt': '2023-07-20T09:00:00.000Z', 'langs': None}

    assert _get_errors(bundled_models.AppBskyFeedPost.Record, data) == []
    assert _get_errors(bundled_models.AppBskyFeedPost.Record, data, _STRICT) == [('null_not_allowed', ('langs',))]


def test_check_nulls_of_a_definition(models: t.Any) -> None:
    part = models.XyzStrictCheck.Part

    check_nulls(part.model_validate({'prev': None}))
    with pytest.raises(ValidationError, match='null_not_allowed'):
        check_nulls(part.model_validate({'prev': 'a', 'fileName': None}))
    with pytest.raises(ValidationError, match='missing'):
        check_nulls(part.model_validate({}))


_PYTHON_NAMED_BLOB = {name: value for name, value in _blob(mime_type='image/png').items() if name != 'mimeType'}


@pytest.mark.parametrize(
    ('data', 'location'),
    [
        ({'max_bytes': 'a'}, ('max_bytes',)),
        ({'maxBytes': 'a', 'max_bytes': 'a'}, ('max_bytes',)),
        ({'part': {'prev': None, 'file_name': 'a'}}, ('part', 'file_name')),
        ({'parts': [{'prev': None}, {'prev': None, 'file_name': 'a'}]}, ('parts', 1, 'file_name')),
        ({'closed': {'py_type': 'xyz.strict.check#part', 'prev': None}}, ('closed', 'py_type')),
        ({'open': {'py_type': 'xyz.strict.check#part', 'prev': None}}, ('open', 'py_type')),
        ({'image': _PYTHON_NAMED_BLOB}, ('image', 'mime_type')),
        ({'image': _blob(ref={'link': _CID})}, ('image', 'ref', 'link')),
    ],
)
def test_strict_mode_refuses_python_names(models: t.Any, data: t.Any, location: t.Tuple[t.Any, ...]) -> None:
    model = models.XyzStrictCheck.Data

    assert _get_errors(model, data) == []
    assert _get_errors(model, data, _STRICT) == [('python_name', location)]


def test_unknown_property_is_not_a_python_name(models: t.Any) -> None:
    assert (
        _get_errors(models.XyzStrictCheck.Data, {'some_thing': 1, 'open': {'$type': 'a.b.c', 'x_y': 1}}, _STRICT) == []
    )


def test_check_names_of_a_definition(models: t.Any) -> None:
    source = {'prev': None, 'file_name': 'a'}
    part = models.XyzStrictCheck.Part.model_validate(source)

    check_names(part, {'prev': None, 'fileName': 'a'})
    with pytest.raises(ValidationError, match='fileName'):
        check_names(part, source)


@pytest.mark.parametrize('data', [{'maxBytes': 'é' * 5}, {'nothing': None}, {'max_bytes': 'a'}, {'link': _CID}])
def test_flag_in_any_mapping(models: t.Any, data: t.Any) -> None:
    assert _get_errors(models.XyzStrictCheck.Data, data, MappingProxyType(_STRICT))


def test_null_that_was_set_is_kept(models: t.Any) -> None:
    model = models.XyzStrictCheck.Data

    assert to_data_model(model(nullable_text=None, nothing=None)) == {'nullableText': None}
    assert to_data_model(model()) == {}


@pytest.mark.parametrize('context', _LOOSE_CONTEXTS)
def test_strict_mode_is_off_without_the_flag(models: t.Any, context: t.Any) -> None:
    assert _get_errors(models.XyzStrictCheck.Data, {'maxBytes': 'é' * 5, 'did': 'nope'}, context) == []


def test_strict_string_format_does_not_imply_strict_lexicon(models: t.Any) -> None:
    errors = _get_errors(
        models.XyzStrictCheck.Data, {'maxBytes': 'é' * 5, 'did': 'nope'}, {'strict_string_format': True}
    )

    assert errors == [('value_error', ('did',))]


def test_graphemes_are_counted_only_if_the_bytes_exceed_the_limit(models: t.Any, segmented: t.List[str]) -> None:
    model = models.XyzStrictCheck.Data

    _get_errors(model, {'maxGraphemes': _FAMILY * 3})
    _get_errors(model, {'maxGraphemes': 'ab'}, _STRICT)
    _get_errors(model, {'bothLimits': 'a' * 41}, _STRICT)
    assert segmented == []

    _get_errors(model, {'maxGraphemes': _ACCENT * 2}, _STRICT)
    assert segmented == [_ACCENT * 2]


def test_errors_do_not_quote_the_value(models: t.Any) -> None:
    with pytest.raises(ValidationError) as e:
        models.XyzStrictCheck.Data.model_validate(
            {'maxBytes': 'é' * 5, 'image': _blob(mimeType='text/secret')}, context=_STRICT
        )

    messages = {error['msg'] for error in e.value.errors()}
    assert messages == {'String should have at most 8 bytes', 'Blob should have a MIME type of image/*, video/mp4'}


def test_strict_constraints_do_not_change_the_dump_and_the_json_schema(models: t.Any) -> None:
    model = models.XyzStrictCheck.Data

    data = model(max_bytes='a', both_limits='b')
    assert json.loads(data.model_dump_json(exclude_none=True, by_alias=True)) == {'maxBytes': 'a', 'bothLimits': 'b'}

    properties = {mode: model.model_json_schema(mode=mode)['properties'] for mode in ('validation', 'serialization')}
    for schema in properties.values():
        assert schema['maxBytes']['anyOf'] == [{'maxLength': 8, 'type': 'string'}, {'type': 'null'}]
        assert schema['known']['anyOf'][0]['maxLength'] == 4
