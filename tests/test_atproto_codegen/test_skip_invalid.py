import importlib
import json
import subprocess
import sys
import typing as t
from pathlib import Path

import pytest
from atproto_cli import atproto_cli
from atproto_client.models.dot_dict import DotDict
from atproto_client.models.utils import get_or_create
from atproto_lexicon.exceptions import LexiconParsingError
from click.testing import CliRunner

PACKAGE = 'skip_invalid_pkg'


def _object(properties: t.Dict[str, t.Any], **overrides: t.Any) -> t.Dict[str, t.Any]:
    return {'type': 'object', 'properties': properties, **overrides}


def _lexicon(nsid: str, defs: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    return {'lexicon': 1, 'id': nsid, 'defs': defs}


def _query(schema: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    return {'type': 'query', 'output': {'encoding': 'application/json', 'schema': schema}}


def _ref(ref: str) -> t.Dict[str, t.Any]:
    return {'type': 'ref', 'ref': ref}


_UNPARSEABLE = _lexicon('xyz.skipping.broken', {'main': {'type': 'space'}})

_LEXICONS = [
    _UNPARSEABLE,
    _lexicon(
        'xyz.skipping.defs',
        {
            'known': _object({'name': {'type': 'string'}}),
            'holder': _object(
                {
                    'unpublished': _ref('xyz.missing.thing'),
                    'skipped': _ref('xyz.skipping.broken'),
                    'missingDef': _ref('#nope'),
                    'malformed': _ref('not a reference'),
                    'list': {'type': 'array', 'items': _ref('xyz.missing.thing')},
                    'open': {'type': 'union', 'refs': ['#known', '#nope']},
                    'closed': {'type': 'union', 'closed': True, 'refs': ['#known', '#nope']},
                    'allMissing': {'type': 'union', 'closed': True, 'refs': ['#nope']},
                    'known': _ref('#known'),
                }
            ),
        },
    ),
    _lexicon('xyz.skipping.getKnown', {'main': _query(_ref('xyz.skipping.defs#known'))}),
    _lexicon('xyz.skipping.getMissing', {'main': _query(_ref('xyz.missing.thing'))}),
    _lexicon('xyz.skipping.getUnion', {'main': _query({'type': 'union', 'refs': ['xyz.skipping.defs#known']})}),
    _lexicon(
        'xyz.skipping.subscribe',
        {
            'main': {'type': 'subscription', 'message': {'schema': {'type': 'union', 'refs': ['#event', '#nope']}}},
            'event': _object({'seq': {'type': 'integer'}}),
        },
    ),
    # both collapse to the same plain alias
    _lexicon('xyz.skipping.audioSettings', {'main': _object({'flat': {'type': 'string'}})}),
    _lexicon('xyz.skipping.audio.settings', {'main': _object({'nested': {'type': 'string'}})}),
]


def _write_lexicons(root: Path, lexicons: t.List[t.Dict[str, t.Any]]) -> Path:
    lexicon_dir = root.joinpath('lexicons')
    lexicon_dir.mkdir()
    for lexicon in lexicons:
        lexicon_dir.joinpath(f'{lexicon["id"]}.json').write_text(json.dumps(lexicon), encoding='utf-8')

    return lexicon_dir


def _run_cli(root: Path, lexicon_dir: Path, package: str, *extra: str) -> t.Any:
    output_dir = str(root.joinpath(package))
    args = ['gen', '--lexicon-dir', str(lexicon_dir), 'custom', '--output-dir', output_dir, '--package', package]
    return CliRunner().invoke(atproto_cli, [*args, *extra])


@pytest.fixture(scope='module')
def output(tmp_path_factory: pytest.TempPathFactory) -> t.Iterator[str]:
    root = tmp_path_factory.mktemp('skip_invalid')
    result = _run_cli(root, _write_lexicons(root, _LEXICONS), PACKAGE, '--skip-invalid')
    assert result.exit_code == 0, result.output

    sys.path.insert(0, str(root))
    yield result.output


@pytest.fixture(scope='module')
def models(output: str) -> t.Any:
    from atproto_client.models.models_loader import load_models

    load_models(f'{PACKAGE}.models')
    return importlib.import_module(f'{PACKAGE}.models')


def test_strict_run_fails_on_the_unparseable_lexicon(tmp_path: Path) -> None:
    result = _run_cli(tmp_path, _write_lexicons(tmp_path, _LEXICONS), 'strict_pkg')

    assert isinstance(result.exception, LexiconParsingError)


def test_strict_run_fails_on_an_unresolved_reference(tmp_path: Path) -> None:
    result = _run_cli(tmp_path, _write_lexicons(tmp_path, _LEXICONS[1:]), 'strict_refs_pkg')

    assert result.exit_code != 0
    assert 'xyz.skipping.defs#nope' in result.output


def test_everything_left_out_is_reported(output: str) -> None:
    for expected in (
        'Skipped xyz.skipping.broken.json',
        "Unresolved reference 'xyz.missing.thing' in xyz.skipping.defs",
        "Unresolved reference 'xyz.skipping.broken' in xyz.skipping.defs",
        "Unresolved reference '#nope' in xyz.skipping.defs",
        "Unresolved reference 'not a reference' in xyz.skipping.defs",
        'Skipped method xyz.skipping.getMissing',
        'Skipped method xyz.skipping.getUnion',
    ):
        assert expected in output


def test_unresolved_references_become_unknown(models: t.Any) -> None:
    defs = models.XyzSkippingDefs
    data = {
        'unpublished': {'a': 1},
        'skipped': {'b': 2},
        'missingDef': {'c': 3},
        'malformed': {'d': 4},
        'list': [{'e': 5}],
        'known': {'name': 'n'},
    }
    holder = get_or_create(data, defs.Holder)

    assert isinstance(holder.unpublished, DotDict)
    assert holder.unpublished.a == 1
    assert (holder.skipped.b, holder.missing_def.c, holder.malformed.d, holder.list[0].e) == (2, 3, 4, 5)
    assert isinstance(holder.known, defs.Known)


def test_unions_keep_their_resolved_members(models: t.Any) -> None:
    defs = models.XyzSkippingDefs
    known = {'$type': 'xyz.skipping.defs#known', 'name': 'n'}
    other = {'$type': 'xyz.skipping.defs#nope', 'value': 1}

    holder = get_or_create({'open': known, 'closed': other, 'allMissing': other}, defs.Holder)

    assert isinstance(holder.open, defs.Known)
    # a closed union that lost a member accepts what it can no longer name
    assert holder.closed.value == 1
    assert holder.all_missing.py_type == 'xyz.skipping.defs#nope'
    assert isinstance(get_or_create({'closed': known}, defs.Holder).closed, defs.Known)


def test_methods_without_a_usable_body_are_skipped(models: t.Any) -> None:
    sync_ns = importlib.import_module(f'{PACKAGE}.namespaces.sync_ns')
    namespace = sync_ns.XyzSkippingNamespace

    assert hasattr(namespace, 'get_known')
    assert not hasattr(namespace, 'get_missing')
    assert not hasattr(namespace, 'get_union')


def test_methods_without_a_usable_body_have_no_descriptor(models: t.Any) -> None:
    assert models.XyzSkippingGetKnown.Main.output is models.XyzSkippingDefs.Known
    assert not hasattr(models.XyzSkippingGetMissing, 'Main')
    assert not hasattr(models.XyzSkippingGetUnion, 'Main')


def test_descriptor_keeps_its_resolved_messages(models: t.Any) -> None:
    module = models.XyzSkippingSubscribe

    assert module.Main.messages == {'#event': module.Event}
    assert module.Message is module.Event


def test_subscription_keeps_its_resolved_messages(models: t.Any) -> None:
    subscriptions = importlib.import_module(f'{PACKAGE}.subscriptions')

    assert list(subscriptions.XYZ_SKIPPING_SUBSCRIBE_MESSAGE_TYPE_TO_MODEL) == ['#event']


def test_colliding_aliases_are_told_apart(models: t.Any) -> None:
    assert models.ids.XyzSkippingAudioSettings == 'xyz.skipping.audioSettings'
    assert models.ids.Xyz_Skipping_Audio_Settings == 'xyz.skipping.audio.settings'
    assert models.XyzSkippingAudioSettings.Main(flat='f').flat == 'f'
    assert models.Xyz_Skipping_Audio_Settings.Main(nested='n').nested == 'n'


def test_nothing_to_generate_is_an_error(tmp_path: Path) -> None:
    result = _run_cli(tmp_path, _write_lexicons(tmp_path, [_UNPARSEABLE]), 'empty_pkg', '--skip-invalid')

    assert result.exit_code != 0
    assert 'None of the .json lexicons could be parsed' in result.output


_STRING: t.Final = {'type': 'string'}
_ARRAY_OF_ITSELF = {'list': {'type': 'array', 'items': _ref('#list')}}
_ARRAYS_OF_EACH_OTHER = {
    'list': {'type': 'array', 'items': _ref('#other')},
    'other': {'type': 'array', 'items': _ref('xyz.broken.shape#list')},
}
_ARRAY_IN_UNION = {
    'main': _object({'value': {'type': 'union', 'closed': True, 'refs': ['#list', '#item']}}),
    'list': {'type': 'array', 'items': _STRING},
    'item': _object({'name': _STRING}),
}
_ARRAY_OF_THE_SDK_IN_UNION = {
    'main': _object({'value': {'type': 'union', 'refs': ['app.bsky.actor.defs#preferences']}}),
}
_QUERY_AS_BODY = {'main': _query(_ref('xyz.fine.get'))}

# the definitions, whether the rest of the lexicon is still generated, a part of the warning and of the error
_BROKEN_SHAPES: t.List[t.Tuple[t.Dict[str, t.Any], bool, str]] = [
    (_ARRAY_OF_ITSELF, True, 'an array in xyz.broken.shape has itself as its items'),
    (_ARRAYS_OF_EACH_OTHER, True, 'an array in xyz.broken.shape has itself as its items'),
    (_ARRAY_IN_UNION, True, "'#list' is a member of a union in xyz.broken.shape but not an object"),
    (_ARRAY_OF_THE_SDK_IN_UNION, True, 'is a member of a union in xyz.broken.shape but not an object'),
    ({'main': _object({'text': {'type': 'string', 'maxLength': -1}})}, False, 'max_length is negative'),
    ({'main': _object({'list': {'type': 'array', 'items': {'type': 'blob', 'maxSize': -1}}})}, False, 'max_size is'),
    ({'main': _object({'text': {'type': 'string', 'maxLength': 2**64}})}, False, 'max_length is too large'),
    ({'main': _object({'text': {'type': 'string', 'minLength': 2**64}})}, False, 'min_length is too large'),
    ({'main': _object({'text': {'type': 'string', 'maxGraphemes': 2**64}})}, False, 'max_graphemes is too large'),
    ({'main': _object({'list': {'type': 'array', 'items': _STRING, 'maxLength': 2**64}})}, False, 'max_length is too'),
    ({'main': _object({'value': {'type': 'union', 'closed': True, 'refs': []}})}, False, 'has no members'),
    (_QUERY_AS_BODY, True, "'xyz.fine.get' names a query, which is not a type"),
]


def _create_shape_lexicons(definitions: t.Dict[str, t.Any], nsid: str = 'xyz.broken.shape') -> t.List[t.Any]:
    return [_lexicon('xyz.fine.get', {'main': _query(_object({'a': _STRING}))}), _lexicon(nsid, definitions)]


def _import_everything(root: Path, package: str) -> None:
    code = f"""
import importlib, pkgutil
from atproto_client.models.models_loader import load_models
load_models('{package}.models')
package = importlib.import_module('{package}')
for info in pkgutil.walk_packages(package.__path__, '{package}.'):
    importlib.import_module(info.name)
assert package.models.XyzFineGet.Main.nsid == 'xyz.fine.get'
"""
    result = subprocess.run(  # noqa: S603
        [sys.executable, '-c', code], cwd=root, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr[-3000:]


@pytest.mark.parametrize(('definitions', 'is_generated', 'message'), _BROKEN_SHAPES)
def test_lexicon_does_not_break_the_package(
    tmp_path: Path, definitions: t.Dict[str, t.Any], is_generated: bool, message: str
) -> None:
    lexicon_dir = _write_lexicons(tmp_path, _create_shape_lexicons(definitions))
    result = _run_cli(tmp_path, lexicon_dir, 'shape_pkg', '--skip-invalid')

    assert result.exit_code == 0, result.output
    assert message in result.output
    assert tmp_path.joinpath('shape_pkg', 'models', 'xyz', 'broken', 'shape.py').exists() is is_generated
    _import_everything(tmp_path, 'shape_pkg')


@pytest.mark.parametrize(('definitions', 'is_generated', 'message'), _BROKEN_SHAPES)
def test_strict_run_names_the_lexicon(
    tmp_path: Path, definitions: t.Dict[str, t.Any], is_generated: bool, message: str
) -> None:
    lexicon_dir = _write_lexicons(tmp_path, _create_shape_lexicons(definitions))
    result = _run_cli(tmp_path, lexicon_dir, 'shape_pkg')

    assert result.exit_code != 0
    output = f'{result.output}{result.exception}'
    assert 'xyz.broken.shape' in output
    assert message in output


def test_lexicon_does_not_replace_a_module_of_the_package(tmp_path: Path) -> None:
    lexicons = _create_shape_lexicons({'main': _object({})}, 'type-conversion.example.a')
    result = _run_cli(tmp_path, _write_lexicons(tmp_path, lexicons), 'module_pkg', '--skip-invalid')

    assert 'Skipped type-conversion.example.a' in result.output
    _import_everything(tmp_path, 'module_pkg')


def test_large_limits_that_pydantic_does_not_get_are_kept(tmp_path: Path) -> None:
    properties = {
        'number': {'type': 'integer', 'minimum': -(2**70), 'maximum': 2**70},
        'text': {'type': 'string', 'minGraphemes': 2**64},
        'data': {'type': 'bytes', 'maxLength': 2**64},
        'file': {'type': 'blob', 'maxSize': 2**64},
    }
    lexicon_dir = _write_lexicons(tmp_path, _create_shape_lexicons({'main': _object(properties)}))
    result = _run_cli(tmp_path, lexicon_dir, 'large_pkg')

    assert result.exit_code == 0, result.output
    _import_everything(tmp_path, 'large_pkg')


def test_union_keeps_its_objects(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lexicon_dir = _write_lexicons(tmp_path, _create_shape_lexicons(_ARRAY_IN_UNION))
    _run_cli(tmp_path, lexicon_dir, 'union_pkg', '--skip-invalid')
    monkeypatch.syspath_prepend(str(tmp_path))
    shape = importlib.import_module('union_pkg.models').XyzBrokenShape

    item = {'$type': 'xyz.broken.shape#item', 'name': 'n'}
    assert isinstance(get_or_create({'value': item}, shape.Main).value, shape.Item)
    assert get_or_create({'value': {'$type': 'a.b.c', 'x': 1}}, shape.Main).value.x == 1


def test_array_of_arrays_of_strings_is_not_endless(tmp_path: Path) -> None:
    definitions = {'outer': {'type': 'array', 'items': _ref('#inner')}, 'inner': {'type': 'array', 'items': _STRING}}
    result = _run_cli(tmp_path, _write_lexicons(tmp_path, _create_shape_lexicons(definitions)), 'nested_pkg')

    assert result.exit_code == 0, result.output
    _import_everything(tmp_path, 'nested_pkg')
