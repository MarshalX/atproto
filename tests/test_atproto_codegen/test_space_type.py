import importlib
import json
import shutil
import sys
import typing as t
from pathlib import Path

import pytest
from atproto_cli import atproto_cli
from atproto_client import Client
from atproto_client.exceptions import ModelError
from atproto_client.models import string_formats
from atproto_client.models.models_loader import load_models
from atproto_client.models.utils import get_or_create
from atproto_lexicon.space_type import SpaceType
from click.testing import CliRunner

# Ref: https://github.com/bluesky-social/atproto/tree/675396f349891c9a153a0046d35c86ec7032bc82/packages/lex/lex/lexicons/com/example
SPACE_LEXICON_DIR = Path(__file__).parent.parent.joinpath('fixtures', 'space_lexicons').absolute()
PACKAGE = 'space_type_pkg'

_SPACE = 'at:space/did:plc:asdf123/com.example.space/default'
_SPACE_RECORD = f'{_SPACE}/did:plc:user1/com.example.spaceRecord/abc123'

_SPACE_REF = {'type': 'string', 'format': 'space-ref'}

_SPACE_TYPES: t.List[t.Dict[str, t.Any]] = [
    {
        'lexicon': 1,
        'id': 'com.example.forum',
        'defs': {'main': {'type': 'space', 'key': 'any', 'collections': ['com.example.spaceRecord']}},
    },
    {
        'lexicon': 1,
        'id': 'com.example.bookmarks',
        'defs': {'main': {'type': 'space', 'key': 'literal:self', 'collections': []}},
    },
]

_LEXICONS: t.List[t.Dict[str, t.Any]] = [
    *_SPACE_TYPES,
    {
        'lexicon': 1,
        'id': 'com.example.getSpace',
        'defs': {
            'main': {
                'type': 'query',
                'parameters': {'type': 'params', 'required': ['space'], 'properties': {'space': _SPACE_REF}},
                'output': {
                    'encoding': 'application/json',
                    'schema': {
                        'type': 'object',
                        'required': ['space'],
                        'properties': {'space': _SPACE_REF, 'related': {'type': 'array', 'items': _SPACE_REF}},
                    },
                },
            }
        },
    },
]


def _generate(root: Path, lexicons: t.List[t.Dict[str, t.Any]], package: str) -> None:
    lexicon_dir = root.joinpath('lexicons')
    lexicon_dir.mkdir(exist_ok=True)
    for lexicon in lexicons:
        lexicon_dir.joinpath(f'{lexicon["id"]}.json').write_text(json.dumps(lexicon), encoding='utf-8')

    output_dir = str(root.joinpath(package))
    args = ['gen', '--lexicon-dir', str(lexicon_dir), 'custom', '--output-dir', output_dir, '--package', package]
    result = CliRunner().invoke(atproto_cli, args)
    assert result.exit_code == 0, result.output


@pytest.fixture(scope='module')
def package(tmp_path_factory: pytest.TempPathFactory) -> t.Iterator[Path]:
    root = tmp_path_factory.mktemp('space_type')
    shutil.copytree(SPACE_LEXICON_DIR, root.joinpath('lexicons'))
    _generate(root, _LEXICONS, PACKAGE)

    sys.path.insert(0, str(root))
    yield root.joinpath(PACKAGE)


@pytest.fixture(scope='module')
def models(package: Path) -> t.Any:
    return importlib.import_module(f'{PACKAGE}.models')


def test_space_ref_fields_are_typed(models: t.Any) -> None:
    params = models.ComExampleGetSpace.Params
    response = models.ComExampleGetSpace.Response

    assert params.model_fields['space'].annotation is string_formats.SpaceRef
    assert response.model_fields['space'].annotation is string_formats.SpaceRef
    assert response.model_fields['related'].annotation == t.Optional[t.List[string_formats.SpaceRef]]


def test_space_ref_fields_are_validated_in_strict_mode(models: t.Any) -> None:
    params = models.ComExampleGetSpace.Params

    assert get_or_create({'space': _SPACE}, params, strict_string_format=True).space == _SPACE
    assert get_or_create({'space': _SPACE_RECORD}, params).space == _SPACE_RECORD
    with pytest.raises(ModelError, match='Invalid space reference'):
        get_or_create({'space': _SPACE_RECORD}, params, strict_string_format=True)


def test_space_type_is_generated(models: t.Any) -> None:
    assert models.ComExampleForum.Main == SpaceType('com.example.forum', 'any', ('com.example.spaceRecord',))
    assert models.ComExampleBookmarks.Main == SpaceType('com.example.bookmarks', 'literal:self')


def test_space_type_has_an_id(models: t.Any) -> None:
    assert models.ids.ComExampleForum == 'com.example.forum'
    assert 'ComExampleForum' in dir(models)


def test_generated_space_type_is_usable(models: t.Any) -> None:
    ref = models.ComExampleBookmarks.Main.ref_for('did:plc:asdf123')

    assert str(ref) == 'at:space/did:plc:asdf123/com.example.bookmarks/self'


def test_load_models_loads_space_types(models: t.Any) -> None:
    load_models(models.__name__)

    assert f'{PACKAGE}.models.com.example.bookmarks' in sys.modules


def test_package_of_space_types_only_is_importable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _generate(tmp_path, _SPACE_TYPES, 'space_types_pkg')

    monkeypatch.syspath_prepend(str(tmp_path))
    models = importlib.import_module('space_types_pkg.models')

    assert models.ids.ComExampleBookmarks == models.ComExampleBookmarks.Main.nsid == 'com.example.bookmarks'


def test_space_type_may_share_its_nsid_with_a_namespace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    post: t.Dict[str, t.Any] = {
        'lexicon': 1,
        'id': 'com.example.forum.post',
        'defs': {'main': {'type': 'record', 'key': 'tid', 'record': {'type': 'object', 'properties': {}}}},
    }
    _generate(tmp_path, [*_SPACE_TYPES, post], 'space_namespace_pkg')

    monkeypatch.syspath_prepend(str(tmp_path))
    models = importlib.import_module('space_namespace_pkg.models')

    assert models.ComExampleForum.Main.nsid == 'com.example.forum'
    assert models.ComExampleForumPost.Record().py_type == 'com.example.forum.post'


def test_definitions_beside_space_type_are_generated(models: t.Any) -> None:
    record = get_or_create({'meta': {'text': 'hello'}}, models.ComExampleSpaceRecord.Record)

    assert isinstance(record.meta, models.ComExampleSpace.Meta)
    assert record.meta.text == 'hello'
    assert models.ids.ComExampleSpace == 'com.example.space'
    assert models.ComExampleSpace.Main == SpaceType('com.example.space', 'any', ('com.example.spaceRecord',))


def test_space_type_has_no_namespace_member(package: Path) -> None:
    sync_ns = importlib.import_module(f'{PACKAGE}.namespaces.sync_ns')
    namespace = sync_ns.ComExampleNamespace(Client())

    assert callable(namespace.get_space)
    assert not hasattr(namespace, 'space')
    assert not hasattr(namespace, 'forum')
    assert not hasattr(namespace, 'bookmarks')
