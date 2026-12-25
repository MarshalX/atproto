import importlib
import json
import sys
import typing as t
from pathlib import Path

import pytest
from atproto_client.models.models_loader import load_models
from atproto_codegen.config import CodegenConfig
from atproto_codegen.exceptions import UnresolvedReferenceError, UnsupportedLexiconError
from atproto_codegen.models.generator import generate_models
from atproto_codegen.namespaces.generator import generate_namespaces

_STRING: t.Final = {'type': 'string'}


def _object(**properties: t.Any) -> t.Dict[str, t.Any]:
    return {'type': 'object', 'properties': properties}


def _query(*output: str) -> t.Dict[str, t.Any]:
    parameters = {'type': 'params', 'properties': {'q': _STRING}}
    schema = _object(**dict.fromkeys(output, _STRING))
    return {'type': 'query', 'parameters': parameters, 'output': {'encoding': 'application/json', 'schema': schema}}


def _generate(
    root: Path, package: str, lexicons: t.Dict[str, t.Dict[str, t.Any]], *, skip_invalid: bool = False
) -> CodegenConfig:
    lexicon_dir = root.joinpath('lexicons')
    lexicon_dir.mkdir()
    for number, (nsid, defs) in enumerate(lexicons.items()):
        lexicon = {'lexicon': 1, 'id': nsid, 'defs': defs}
        lexicon_dir.joinpath(f'{number}.json').write_text(json.dumps(lexicon), encoding='UTF-8')

    config = CodegenConfig(
        emit_lexicon_dirs=(lexicon_dir,), output_dir=root.joinpath(package), package=package, skip_invalid=skip_invalid
    )
    generate_models(config)
    generate_namespaces(config)
    return config


@pytest.fixture
def importable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.syspath_prepend(str(tmp_path))
    return tmp_path


def test_lexicon_does_not_take_a_name_of_the_sdk(importable: Path) -> None:
    subject = {'type': 'ref', 'ref': 'com.atproto.repo.strongRef'}
    _generate(
        importable,
        'takeover_pkg',
        {
            'com.example.note': {'main': _object(subject=subject)},
            'com.atproto-repo.strongRef': {'main': _object(evil=_STRING)},
        },
    )
    load_models('takeover_pkg.models')
    models = importlib.import_module('takeover_pkg.models')

    assert models.ComAtprotoRepoStrongRef is sys.modules['atproto_client.models.com.atproto.repo.strong_ref']
    assert models.Com_AtprotoRepo_StrongRef.Main(evil='a').evil == 'a'
    note = models.ComExampleNote.Main.model_validate({'subject': {'uri': 'at://a', 'cid': 'b'}})
    assert note.subject.cid == 'b'


def test_reference_to_an_absent_lexicon_does_not_resolve_to_a_similar_one(tmp_path: Path) -> None:
    main = _object(subject={'type': 'ref', 'ref': 'com.atproto-repo.strongRef'})

    with pytest.raises(UnresolvedReferenceError, match='atproto-repo'):
        _generate(tmp_path, 'similar_pkg', {'com.example.note': {'main': main}})


def test_similar_lexicons_of_one_package_are_kept_apart(importable: Path) -> None:
    names = ['xyz.a.b.get', 'xyz.a-b.get', 'xyz.a--b.get']
    _generate(importable, 'similar_names_pkg', {nsid: {'main': _query(f'field{i}')} for i, nsid in enumerate(names)})
    models = importlib.import_module('similar_names_pkg.models')

    aliases = {alias: getattr(models.ids, alias) for alias in vars(type(models.ids)) if not alias.startswith('_')}
    assert aliases == {'XyzABGet': 'xyz.a.b.get', 'Xyz_AB_Get': 'xyz.a--b.get', 'Xyz_AB_Get_2': 'xyz.a-b.get'}

    namespaces = importlib.import_module('similar_names_pkg.namespaces.sync_ns')
    assert "'xyz.a.b.get'" in importable.joinpath('similar_names_pkg', 'namespaces', 'sync_ns.py').read_text(
        encoding='UTF-8'
    )
    root = namespaces.XyzNamespace(None)
    assert type(root.a_b) is not type(root.a.b)


@pytest.mark.parametrize('name', ['models', 't'])
def test_method_does_not_replace_a_name_of_annotations(importable: Path, name: str) -> None:
    package = f'method_{name}_pkg'
    _generate(importable, package, {f'com.example.{name}': {'main': _query()}, 'com.example.zoo': {'main': _query()}})

    for module in ('sync_ns', 'async_ns'):
        namespace = importlib.import_module(f'{package}.namespaces.{module}').ComExampleNamespace
        assert callable(getattr(namespace, f'{name}_'))
        assert t.get_type_hints(namespace.zoo, vars(importlib.import_module(f'{package}.namespaces.{module}')))


_CONFLICTS: t.List[t.Tuple[t.Dict[str, t.Dict[str, t.Any]], str]] = [
    ({'com.example.a': {'main': _object(**{'a-b': _STRING, 'a_b': _STRING})}}, "'a_b'"),
    ({'com.example.a': {'main': _object(inner=_object(aB=_STRING, a_b=_STRING))}}, "'a_b'"),
    ({'com.example.a': {'main': _query('a b', 'a~b')}}, "'a~b'"),
    ({'com.example.a': {'item': _object(), 'Item': _object()}}, "'Item'"),
    ({'com.example.a': {'main': _query(), 'params': _object(), 'paramsDef': _object()}}, "'paramsDef'"),
    ({'com.example.getURL': {'main': _object()}, 'com.example.getUrl': {'main': _object()}}, "'com.example.getURL'"),
]


@pytest.mark.parametrize(('lexicons', 'name'), _CONFLICTS)
def test_equal_names_are_an_error(tmp_path: Path, lexicons: t.Dict[str, t.Dict[str, t.Any]], name: str) -> None:
    with pytest.raises(UnsupportedLexiconError, match=name):
        _generate(tmp_path, 'equal_pkg', lexicons)


def test_lexicon_with_equal_names_is_skipped(tmp_path: Path) -> None:
    lexicons = {'com.example.a': {'main': _object(aB=_STRING, a_b=_STRING)}, 'com.example.b': {'main': _object()}}
    config = _generate(tmp_path, 'skipped_pkg', lexicons, skip_invalid=True)

    assert [path.name for path in config.models_output_dir.joinpath('com', 'example').glob('?.py')] == ['b.py']


@pytest.mark.parametrize(
    'ref', ['com.example.defs#', 'com.example.call', 'com.example.call#main', '#main', 'com.atproto.sync.getBlob#main']
)
def test_reference_that_does_not_name_a_type(tmp_path: Path, ref: str) -> None:
    caller = _query()
    caller['output']['schema']['properties']['x'] = {'type': 'ref', 'ref': ref}
    lexicons = {
        'com.example.defs': {'main': _object()},
        'com.example.call': {'main': _query()},
        'com.example.caller': {'main': caller},
    }

    with pytest.raises(UnresolvedReferenceError):
        _generate(tmp_path, 'refs_pkg', lexicons)


def test_model_of_an_inline_object_keeps_reserved_names_free(importable: Path) -> None:
    definition = _object(ref=_object(a=_STRING), image={'type': 'blob'})
    _generate(importable, 'inline_pkg', {'com.example.defs': {'blob': definition}})
    load_models('inline_pkg.models')
    models = importlib.import_module('inline_pkg.models')

    ref = models.ComExampleDefs.Blob.model_validate({'ref': {'a': 'b'}}).ref
    assert (type(ref).__name__, ref.a) == ('BlobRefObject', 'b')
    image = {'$type': 'blob', 'ref': {'$link': 'a'}, 'mimeType': 'image/png', 'size': 1}
    assert models.ComExampleDefs.Blob.model_validate({'image': image}).image.size == 1
