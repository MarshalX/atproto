"""Lexicons come from the network, so no string of theirs may become code of the generated package."""

import ast
import builtins
import json
import re
import subprocess
import sys
import typing as t
from collections import Counter
from pathlib import Path

import pytest
import typing_extensions as te
from atproto_codegen.config import CodegenConfig
from atproto_codegen.models.generator import generate_models
from atproto_codegen.namespaces.generator import generate_namespaces
from atproto_codegen.subscriptions.generator import generate_subscriptions
from atproto_codegen.utils import get_def_model_name, to_comment_text, to_docstring_text, to_identifier
from atproto_lexicon import models as lexicon_models
from atproto_lexicon.parser import lexicon_parse
from pydantic import BaseModel

_MARK = 'PWNED'
_CALL = f'{_MARK}()'
_BENIGN = 'a-b~c'

# an encoding may not have a space, a comma or a semicolon, and a definition name no `#` and no `.`
_PAYLOADS = [
    _CALL,
    f'x\n{_CALL}\n',
    f'x\r{_CALL}\r',
    f'x\x0c{_CALL}',
    f'x\u2028{_CALL}\u2029{_CALL}\x85{_CALL}',
    f'"""\n{_CALL}\n"""',
    f'\\"""\n{_CALL}\n"""',
    f"'\n{_CALL}\n'",
    f'"\n{_CALL}\n"',
    f"'+{_CALL}+'",
    f'"+{_CALL}+"',
    f'\\\n{_CALL}',
    'x\\',
    'x"',
    f'\x00{_CALL}',
    f'{{{_CALL}}}',
    f'__{_CALL}__',
]

#: Fields that the parser limits to a safe alphabet, so that no payload gets into them.
_LIMITED_FIELDS = {('LexiconDoc', 'id'), ('LexRecord', 'key'), ('LexSpace', 'key'), ('LexSpace', 'collections')}

#: They only pass their fields on.
_BASE_MODELS = {'BaseModel', 'LexBase', 'LexDefinitionBase', 'LexPrimitiveBase'}


def _object(text: str, properties: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    names = list(properties)
    return {'type': 'object', 'description': text, 'properties': properties, 'required': names, 'nullable': names}


def _create_lexicons(text: str) -> t.List[t.Dict[str, t.Any]]:
    """Create lexicons with the text in every string that they may have."""
    ref = f'com.example.defs#{text}'
    described = {'description': text}
    string = {'type': 'string', **described, 'format': text, 'default': text}
    primitives: t.Dict[str, t.Any] = {
        text: string,
        f'{text}1': {'type': 'string', **described, 'const': text},
        f'{text}2': {'type': 'string', **described, 'enum': [text]},
        f'{text}3': {'type': 'string', **described, 'knownValues': [text, ref]},
        f'{text}4': {'type': 'boolean', **described, 'default': True},
        f'{text}5': {'type': 'integer', **described, 'default': 1},
        f'{text}6': {'type': 'string'},
    }
    types: t.Dict[str, t.Any] = {
        **primitives,
        f'{text}7': {'type': 'unknown', **described},
        f'{text}8': {'type': 'cid-link', **described},
        f'{text}9': {'type': 'bytes', **described},
        f'{text}10': {'type': 'blob', **described, 'accept': [text]},
        f'{text}11': {'type': 'ref', **described, 'ref': ref},
        f'{text}12': {'type': 'union', **described, 'refs': [ref, 'com.example.defs#other']},
        f'{text}13': {'type': 'union', **described, 'refs': [ref, 'com.example.defs#other'], 'closed': True},
        f'{text}14': {'type': 'array', **described, 'items': string},
        f'{text}15': _object(text, {text: string}),
        f'{text}16': {'type': 'array', 'items': _object(text, {text: string})},
    }
    params = {'type': 'params', **described, 'properties': primitives, 'required': [text]}
    body = {**described, 'encoding': text, 'schema': _object(text, types)}
    ref_body = {**described, 'encoding': text, 'schema': {'type': 'ref', **described, 'ref': ref}}
    errors = [{'name': text, **described}]
    subscription = {
        'type': 'subscription',
        **described,
        'parameters': params,
        'message': {**described, 'schema': {'type': 'union', **described, 'refs': [f'#{text}', ref]}},
        'errors': errors,
        'infos': errors,
    }
    query = {'type': 'query', **described, 'parameters': params, 'errors': errors}
    procedure = {**query, 'type': 'procedure'}
    permissions = [{'type': 'permission', **described, 'resource': text}]
    languages = {'title': text, 'title:lang': {text: text}}

    definitions = {
        'defs': {
            text: _object(text, types),
            'other': _object(text, types),
            'token': {'type': 'token', **described},
            **{
                f'{text}{name}': item for name, item in types.items() if item['type'] not in {'ref', 'union', 'unknown'}
            },
            f'{text}token': {'type': 'token'},
        },
        'record': {'main': {'type': 'record', **described, 'key': 'any', 'record': _object(text, types)}},
        'query': {'main': {**query, 'output': body}},
        'getRef': {'main': {**query, 'output': ref_body}},
        'getRaw': {'main': {**query, 'output': {'encoding': text}}},
        'call': {'main': {**procedure, 'input': body, 'output': body}},
        'callRef': {'main': {**procedure, 'input': ref_body, 'output': ref_body}},
        'listen': {'main': subscription, text: _object(text, types)},
        'listenJson': {'main': {**subscription, 'subprotocol': text}, text: _object(text, types)},
        'space': {'main': {'type': 'space', **described, 'key': 'any', 'collections': ['com.example.a'], **languages}},
        'permissions': {
            'main': {
                'type': 'permission-set',
                **described,
                **languages,
                'detail': text,
                'detail:lang': {text: text},
                'permissions': permissions,
            }
        },
    }
    return [
        {'lexicon': 1, 'id': f'com.example.{name}', **described, 'defs': defs} for name, defs in definitions.items()
    ]


def _generate(root: Path, package: str, lexicons: t.List[t.Dict[str, t.Any]]) -> Path:
    lexicon_dir = root.joinpath(f'{package}_lexicons')
    lexicon_dir.mkdir()
    for lexicon in lexicons:
        lexicon_dir.joinpath(f'{lexicon["id"]}.json').write_text(json.dumps(lexicon), encoding='UTF-8')

    output_dir = root.joinpath(package)
    config = CodegenConfig(emit_lexicon_dirs=(lexicon_dir,), output_dir=output_dir, package=package)
    for generate in (generate_models, generate_namespaces, generate_subscriptions):
        generate(config)

    return output_dir


def _count_nodes(package: Path) -> t.Dict[str, t.Dict[str, int]]:
    """Count the syntax nodes of each module. Code out of a string would add some."""
    modules = {}
    for path in sorted(package.rglob('*.py')):
        nodes = ast.walk(ast.parse(path.read_text(encoding='UTF-8')))
        modules[str(path.relative_to(package))] = dict(Counter(type(node).__name__ for node in nodes))

    return modules


def _import_everything(package: Path) -> str:
    """Import the package and build its models. Returns how often the code of a payload ran."""
    code = f"""
import builtins, importlib, pkgutil
calls = []
builtins.{_MARK} = lambda: calls.append(1)
from atproto_client.models.models_loader import load_models
load_models({f'{package.name}.models'!r})
package = importlib.import_module({package.name!r})
for info in list(pkgutil.walk_packages(package.__path__, package.__name__ + '.')):
    module = importlib.import_module(info.name)
    getattr(module, 'Main', None)
print(len(calls))
"""
    result = subprocess.run(  # noqa: S603
        [sys.executable, '-c', code], cwd=package.parent, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr[-3000:]
    return result.stdout.strip()


@pytest.fixture
def lenient_parser(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let control characters into names, as the generator must not rely on the parser."""
    monkeypatch.setattr(lexicon_models, '_CONTROL_CHARS_REGEX', re.compile(r'(?!)'))


@pytest.fixture(scope='module')
def expected_nodes(tmp_path_factory: pytest.TempPathFactory) -> t.Dict[str, t.Dict[str, int]]:
    return _count_nodes(_generate(tmp_path_factory.mktemp('benign'), 'benign', _create_lexicons(_BENIGN)))


@pytest.mark.usefixtures('lenient_parser')
@pytest.mark.parametrize('payload', _PAYLOADS)
def test_no_string_becomes_code(tmp_path: Path, payload: str, expected_nodes: t.Dict[str, t.Dict[str, int]]) -> None:
    package = _generate(tmp_path, 'hostile', _create_lexicons(payload))

    assert _count_nodes(package) == expected_nodes
    assert _import_everything(package) == '0'


# mathematical letters, which Python reads as plain ones and which have no case of their own
@pytest.mark.parametrize(
    'lookalikes', [{}, {'str': '\U0001d42c\U0001d42d\U0001d42b', 'BlobRef': '\U0001d401lob\U0001d411ef'}]
)
def test_no_name_replaces_a_type_of_another_field(tmp_path: Path, lookalikes: t.Dict[str, str]) -> None:
    imported = ['base', 'models', 't', 'te', 'method', 'Field', 'BlobRef', 'CIDType', 'UnknownType', 'dotDict']
    imported += ['bytesType', 'stringFormats', 'strictLexicon', 'unknownUnion', 'spaceType', 'modelsLoader']
    names = [lookalikes.get(name, name) for name in (*dir(builtins), *imported)]
    properties: t.Dict[str, t.Any] = {name: {'type': 'string', 'default': _CALL} for name in names}
    properties.update(
        {
            'zText': {'type': 'string'},
            'zCount': {'type': 'integer'},
            'zFlag': {'type': 'boolean'},
            'zFormat': {'type': 'string', 'format': 'did'},
            'zList': {'type': 'array', 'items': {'type': 'string'}},
        }
    )
    params = {'type': 'params', 'properties': properties}
    z_types: t.Dict[str, t.Any] = {
        'zBytes': {'type': 'bytes'},
        'zLink': {'type': 'cid-link'},
        'zBlob': {'type': 'blob'},
    }
    z_types.update({'zAny': {'type': 'unknown'}, 'zUnion': {'type': 'union', 'refs': ['#part', '#other']}})
    schema = {'type': 'object', 'properties': {**properties, **z_types}}
    body = {'encoding': 'application/json', 'schema': schema}
    call = {'type': 'procedure', 'parameters': params, 'input': body, 'output': body}
    names_of_modules = ['__getattr__', '__name__', '__builtins__', '__all__', '\u1d47ase', 'field', 'blobRef']
    definitions: t.Dict[str, t.Any] = {name: {'type': 'token'} for name in names_of_modules}
    definitions.update({name: {'type': 'object', 'properties': {}} for name in ('part', 'other')})

    package = _generate(
        tmp_path, 'shadowed', [{'lexicon': 1, 'id': 'com.example.call', 'defs': {'main': call, **definitions}}]
    )

    assert _import_everything(package) == '0'


def _get_children(value: object) -> t.List[object]:
    if isinstance(value, dict):
        items = t.cast('t.Dict[object, object]', value)
        return [*items, *items.values()]

    return list(t.cast('t.Sequence[object]', value)) if isinstance(value, (list, tuple)) else []


def _has_mark(value: object) -> bool:
    return _MARK in value if isinstance(value, str) else any(map(_has_mark, _get_children(value)))


def _iter_models(value: object) -> t.Iterator[BaseModel]:
    children = _get_children(value)
    if isinstance(value, BaseModel):
        yield value
        children = [getattr(value, name) for name in type(value).model_fields]

    for child in children:
        yield from _iter_models(child)


def _may_hold_text(annotation: t.Any) -> bool:
    if t.get_origin(annotation) is te.Literal:
        return False

    return annotation is str or any(_may_hold_text(argument) for argument in t.get_args(annotation))


def test_every_string_of_a_lexicon_has_a_payload() -> None:
    covered = {
        (type(model).__name__, name)
        for lexicon in _create_lexicons(_CALL)
        for model in _iter_models(lexicon_parse(lexicon))
        for name in type(model).model_fields
        if _has_mark(getattr(model, name))
    }
    expected = {
        (model.__name__, name)
        for model in vars(lexicon_models).values()
        if isinstance(model, type) and issubclass(model, BaseModel) and model.__name__ not in _BASE_MODELS
        for name, field in model.model_fields.items()
        if _may_hold_text(field.annotation)
    }

    assert expected - covered == _LIMITED_FIELDS


@pytest.mark.parametrize(
    ('text', 'comment'),
    [
        ('a\nb\r\nc\x0bd\x0ce\x1cf\x85g\u2028h', 'a b c d e f g h'),
        ('a\x00b\x1b[31m\ud800', 'ab[31m'),
        ('.. include:: /etc/passwd', '\\.. include:: /etc/passwd'),
        ('\x00.. raw:: html', '\\.. raw:: html'),
        ('it is \u05d0 \U0001f468\u200d\U0001f469', 'it is \u05d0 \U0001f468\u200d\U0001f469'),
    ],
)
def test_comment_text(text: str, comment: str) -> None:
    assert to_comment_text(text) == comment


@pytest.mark.parametrize('text', ['a"""b', 'a\\', '"\x00""', '\\"""', '.. raw:: html', 'a\\N{DASH}\\x'])
def test_docstring_text(text: str) -> None:
    source = f'"""{to_docstring_text(text)}."""'

    assert ast.literal_eval(source) == f'{to_comment_text(text)}.'


@pytest.mark.parametrize(
    ('name', 'identifier'),
    [
        ('a-b c', 'a_b_c'),
        ('1a', '_1a'),
        ('', '_'),
        ('class', 'class_'),
        ('\uff43lass', 'class_'),
        ('a\nb()', 'a_b__'),
        ('\u0301a', '_\u0301a'),
        ('\u5b57', '\u5b57'),
    ],
)
def test_identifier(name: str, identifier: str) -> None:
    assert to_identifier(name) == identifier
    assert to_identifier(name).isidentifier()


@pytest.mark.parametrize(
    ('name', 'class_name'),
    [('__getattr__', 'Def__getattr__'), ('\u1d47ase', 'Base'), ('\u1d47lobRef', 'BlobRef_'), ('_a', '_a')],
)
def test_definition_does_not_replace_a_name_of_its_module(name: str, class_name: str) -> None:
    assert get_def_model_name(name) == class_name
