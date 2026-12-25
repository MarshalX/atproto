import importlib
import json
import subprocess
import sys
import typing as t
from pathlib import Path

import pytest
import typing_extensions as te
from atproto_codegen.config import CodegenConfig
from atproto_codegen.models.generator import generate_models
from atproto_lexicon import method
from pydantic import ValidationError

PACKAGE = 'descriptors_pkg'
_JSON = 'application/json'


def _object(properties: t.Dict[str, t.Any], **overrides: t.Any) -> t.Dict[str, t.Any]:
    return {'type': 'object', 'properties': properties, **overrides}


def _lexicon(nsid: str, defs: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    return {'lexicon': 1, 'id': nsid, 'defs': defs}


def _body(schema: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    return {'encoding': _JSON, 'schema': schema}


_STRING = {'type': 'string'}
_NAMED = _object({'value': _STRING}, required=['value'])
_COLLIDING = dict.fromkeys(('serverParams', 'serverData', 'errorName', 'message', 'params', 'data', 'response'), _NAMED)

_LEXICONS = [
    _lexicon('xyz.descr.defs', {'view': _NAMED, 'event': _NAMED}),
    _lexicon(
        'xyz.descr.list',
        {
            'main': {
                'type': 'query',
                'parameters': {
                    'type': 'params',
                    'required': ['q'],
                    'properties': {
                        'q': _STRING,
                        'limit': {'type': 'integer', 'default': 50, 'minimum': 1, 'maximum': 100},
                        'cursor': _STRING,
                    },
                },
                'output': _body({'type': 'ref', 'ref': 'xyz.descr.defs#view'}),
                'errors': [{'name': 'NotFound'}, {'name': 'Blocked', 'description': 'Blocked.'}],
            }
        },
    ),
    _lexicon('xyz.descr.ping', {'main': {'type': 'query', 'parameters': {'type': 'params', 'properties': {}}}}),
    _lexicon('xyz.descr.download', {'main': {'type': 'query', 'output': {'encoding': 'application/vnd.ipld.car'}}}),
    _lexicon(
        'xyz.descr.create',
        {
            'main': {
                'type': 'procedure',
                'input': _body(
                    _object(
                        {
                            'name': _STRING,
                            'count': {'type': 'integer', 'default': 3, 'minimum': 1},
                            'size': {'type': 'integer', 'default': 4},
                            'nested': {'type': 'ref', 'ref': '#nested'},
                        },
                        required=['name'],
                        nullable=['size'],
                    )
                ),
                'output': _body(_object({'uri': _STRING}, required=['uri'])),
            },
            'nested': _object({'size': {'type': 'integer', 'default': 7, 'minimum': 1}}),
        },
    ),
    _lexicon(
        'xyz.descr.colliding',
        {
            'main': {
                'type': 'procedure',
                'parameters': {'type': 'params', 'properties': {'limit': {'type': 'integer', 'default': 1}}},
                'input': _body(
                    _object({'own': {'type': 'ref', 'ref': '#serverData'}, 'count': {'type': 'integer', 'default': 2}})
                ),
                'output': _body(_object({'params': {'type': 'ref', 'ref': '#serverParams'}})),
                'errors': [{'name': 'Bad'}],
            },
            **_COLLIDING,
        },
    ),
    _lexicon(
        'xyz.descr.listen',
        {
            'main': {
                'type': 'subscription',
                'message': {'schema': {'type': 'union', 'refs': ['#message', 'xyz.descr.defs#event']}},
            },
            **_COLLIDING,
        },
    ),
    _lexicon(
        'xyz.descr.tail',
        {
            'main': {
                'type': 'subscription',
                'message': {'schema': {'type': 'union', 'refs': ['#event']}},
                'errors': [{'name': 'FutureCursor'}],
                'infos': [{'name': 'OutdatedCursor'}],
                'subprotocol': 'xrpc.v1.json',
            },
            'event': _NAMED,
        },
    ),
    # nothing but methods defines the names, so these stay as they are
    _lexicon('xyz.descr.plain', {'message': _NAMED, 'serverParams': _NAMED}),
]


@pytest.fixture(scope='module')
def models(tmp_path_factory: pytest.TempPathFactory) -> t.Any:
    root = tmp_path_factory.mktemp('descriptors')
    lexicon_dir = root.joinpath('lexicons')
    lexicon_dir.mkdir()
    for lexicon in _LEXICONS:
        lexicon_dir.joinpath(f'{lexicon["id"]}.json').write_text(json.dumps(lexicon), encoding='UTF-8')

    generate_models(CodegenConfig(emit_lexicon_dirs=(lexicon_dir,), output_dir=root.joinpath(PACKAGE), package=PACKAGE))

    sys.path.insert(0, str(root))
    return importlib.import_module(f'{PACKAGE}.models')


def test_server_module_passes_the_linter(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    lexicon = next(item for item in _LEXICONS if item['id'] == 'xyz.descr.create')
    tmp_path.joinpath('create.json').write_text(json.dumps(lexicon), encoding='UTF-8')

    generate_models(
        CodegenConfig(emit_lexicon_dirs=(tmp_path,), output_dir=tmp_path.joinpath('linted'), package='linted')
    )

    assert 'TC001' not in ''.join(capfd.readouterr())


def test_server_module_is_loaded_on_first_access(models: t.Any) -> None:
    server_module = f'{PACKAGE}.models.xyz.descr._ping'
    module = models.XyzDescrPing
    assert server_module not in sys.modules
    assert not hasattr(module, 'Unknown')
    assert server_module not in sys.modules

    assert module.Main is module.Main
    assert server_module in sys.modules
    assert 'Main' in vars(module)


def test_query_with_a_foreign_output(models: t.Any) -> None:
    module = models.XyzDescrList
    main = module.Main

    assert isinstance(main, method.Query)
    assert isinstance(main.output_ref, method.Lazy)
    assert main.output is models.XyzDescrDefs.View
    assert main.errors == ('NotFound', 'Blocked')
    assert t.get_args(module.ErrorName) == main.errors


def test_defaults_apply_to_the_server_only(models: t.Any) -> None:
    module = models.XyzDescrList

    assert module.Params(q='a').limit is None
    assert module.ServerParams(q='a').limit == 50
    assert module.ServerParams(q='a').cursor is None
    assert module.ServerParams(q='a', limit=7).limit == 7
    with pytest.raises(ValidationError):
        module.ServerParams(q='a', limit=101)


def test_absent_parts(models: t.Any) -> None:
    module = models.XyzDescrPing

    assert (module.ServerParams, module.Main.params, module.Main.output) == (None, None, None)
    assert module.ErrorName is te.Never
    assert module.Main.errors == ()


def test_raw_output(models: t.Any) -> None:
    main = models.XyzDescrDownload.Main

    assert (main.output, main.output_encoding) == (bytes, 'application/vnd.ipld.car')


def test_input_defaults_apply_to_the_top_level_of_the_server_model(models: t.Any) -> None:
    module = models.XyzDescrCreate
    data: t.Dict[str, t.Any] = {'name': 'a', 'nested': {}}

    assert module.Main.input is module.ServerData
    assert module.Main.output is module.Response
    assert module.ServerData.model_validate(data).count == 3
    assert module.Data.model_validate(data).count is None
    # a definition keeps the value as it was sent
    assert module.ServerData.model_validate(data).nested.size is None


@pytest.mark.parametrize('name', ['XyzDescrColliding', 'XyzDescrListen'])
def test_definitions_do_not_shadow_the_names_of_a_method(models: t.Any, name: str) -> None:
    module = getattr(models, name)
    names: t.Dict[str, t.Any] = vars(module)
    definitions = [value for key, value in names.items() if key.endswith('Def')]

    assert module.Main.nsid == getattr(models.ids, name)
    assert definitions
    assert all(definition(value='a').value == 'a' for definition in definitions)


def test_colliding_procedure(models: t.Any) -> None:
    module = models.XyzDescrColliding

    with pytest.raises(ValidationError):
        module.Main.params(limit=None)
    assert module.Main.params().limit == 1
    assert t.get_args(module.ErrorName) == ('Bad',)

    data = module.Main.input.model_validate({'own': {'value': 'a'}})
    assert isinstance(data.own, module.ServerDataDef)
    assert data.count == 2

    output = module.Main.output.model_validate({'params': {'value': 'b'}})
    assert isinstance(output.params, module.ServerParamsDef)


def test_colliding_subscription(models: t.Any) -> None:
    module = models.XyzDescrListen

    assert module.Main.messages == {'#message': module.MessageDef, 'xyz.descr.defs#event': models.XyzDescrDefs.Event}
    assert module.MessageDef(value='a').py_type == 'xyz.descr.listen#message'


def test_declarations_of_a_subscription(models: t.Any) -> None:
    main = models.XyzDescrTail.Main

    assert (main.errors, main.infos, main.subprotocol) == (('FutureCursor',), ('OutdatedCursor',), 'xrpc.v1.json')
    assert t.get_args(models.XyzDescrTail.ErrorName) == ('FutureCursor',)

    silent = models.XyzDescrListen.Main
    assert (silent.errors, silent.infos, silent.subprotocol) == ((), (), None)


def test_nullable_input_with_a_default(models: t.Any) -> None:
    model = models.XyzDescrCreate.ServerData
    context = {'strict_lexicon': True}

    assert model.model_validate({'name': 'a'}, context=context).size == 4
    assert model.model_validate({'name': 'a', 'size': None}, context=context).size is None


def test_definitions_outside_of_methods_keep_their_names(models: t.Any) -> None:
    module = models.XyzDescrPlain

    assert module.Message(value='a').value == 'a'
    assert module.ServerParams(value='a').value == 'a'
    assert not hasattr(module, 'Main')


def test_clients_do_not_load_server_modules() -> None:
    code = (
        'import sys\n'
        'from atproto_client.models.models_loader import load_models\n'
        'load_models()\n'
        'names = [name for name in sys.modules if name.startswith("atproto_client.models.")]\n'
        'print([name for name in names if name.rpartition(".")[2].startswith("_")], len(names) > 300)'
    )
    output = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True)  # noqa: S603

    assert output.stdout.strip() == '[] True'
