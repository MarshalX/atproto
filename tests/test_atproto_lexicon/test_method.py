import dataclasses
import json
import typing as t
from pathlib import Path

import pytest
from atproto_client import models
from atproto_lexicon import method

_LEXICON_DIR = Path(__file__).parent.parent.parent.joinpath('lexicons')
_METHOD_TYPES = {'query', 'procedure', 'subscription'}


def _load_methods() -> t.Dict[str, t.Dict[str, t.Any]]:
    lexicons = [json.loads(path.read_text(encoding='UTF-8')) for path in sorted(_LEXICON_DIR.glob('*.json'))]
    mains = {lexicon['id']: lexicon['defs'].get('main', {}) for lexicon in lexicons}
    return {nsid: main for nsid, main in mains.items() if main.get('type') in _METHOD_TYPES}


_METHODS = _load_methods()


def _get_module(nsid: str) -> t.Any:
    return getattr(models, ''.join(part[0].upper() + part[1:] for part in nsid.split('.')))


def _get_ref_model(nsid: str, ref: str) -> t.Any:
    ref_nsid, _, name = ref.partition('#')
    module = _get_module(ref_nsid or nsid)
    return getattr(module, name[0].upper() + name[1:] if name else 'Main')


def _get_expected_body(nsid: str, body: t.Optional[t.Dict[str, t.Any]], inline_name: str) -> t.Any:
    if body is None:
        return None

    schema = body.get('schema')
    if schema is None:
        return bytes
    if schema['type'] == 'ref':
        return _get_ref_model(nsid, schema['ref'])

    return getattr(_get_module(nsid), inline_name)


def _get_encoding(body: t.Optional[t.Dict[str, t.Any]]) -> t.Optional[str]:
    return None if body is None else body['encoding']


def test_all_kinds_of_methods_are_bundled() -> None:
    assert {main['type'] for main in _METHODS.values()} == _METHOD_TYPES


@pytest.mark.parametrize('nsid', _METHODS)
def test_descriptor_agrees_with_its_lexicon(nsid: str) -> None:
    lexicon = _METHODS[nsid]
    module = _get_module(nsid)
    descriptor = module.Main

    assert type(descriptor).__name__ == lexicon['type'].capitalize()
    assert descriptor.nsid == nsid
    assert descriptor.errors == tuple(error['name'] for error in lexicon.get('errors', []))
    assert descriptor.params is module.ServerParams

    if lexicon['type'] == 'subscription':
        return

    output = lexicon.get('output')
    assert descriptor.output is _get_expected_body(nsid, output, 'Response')
    assert descriptor.output_encoding == _get_encoding(output)

    if lexicon['type'] == 'procedure':
        body = lexicon.get('input')
        assert descriptor.input is _get_expected_body(nsid, body, 'ServerData')
        assert descriptor.input_encoding == _get_encoding(body)


@pytest.mark.parametrize('nsid', _METHODS)
def test_params_carry_the_defaults_of_the_lexicon(nsid: str) -> None:
    schema = _METHODS[nsid].get('parameters', {})
    properties = schema.get('properties', {})
    params = _get_module(nsid).Main.params

    if not properties:
        assert params is None
        return

    params.model_rebuild()
    fields = {field.alias or name: field for name, field in params.model_fields.items()}
    assert fields.keys() == properties.keys()
    for name, definition in properties.items():
        is_required = name in schema.get('required', []) and 'default' not in definition
        assert fields[name].is_required() is is_required
        assert is_required or fields[name].default == definition.get('default')


@pytest.mark.parametrize('nsid', [nsid for nsid, main in _METHODS.items() if main['type'] == 'subscription'])
def test_messages_of_a_subscription(nsid: str) -> None:
    lexicon = _METHODS[nsid]
    refs = lexicon['message']['schema']['refs']
    descriptor = _get_module(nsid).Main

    assert descriptor.messages == {ref: _get_ref_model(nsid, ref) for ref in refs}
    assert set(t.get_args(_get_module(nsid).Message) or [_get_module(nsid).Message]) == set(
        descriptor.messages.values()
    )
    assert descriptor.infos == tuple(info['name'] for info in lexicon.get('infos', []))


def test_lazy_type_is_loaded_on_access() -> None:
    loaded = []

    def load() -> t.Type[int]:
        loaded.append(True)
        return int

    descriptor = method.Procedure[None, int, int]('com.example.a', input_ref=method.Lazy(load), output_ref=int)
    assert not loaded

    assert descriptor.input is int
    assert descriptor.output is int
    assert loaded == [True]


def test_omitted_parts_are_none() -> None:
    procedure = method.Procedure[None, None, None]('com.example.a')
    subscription = method.Subscription[None, int]('com.example.b')

    assert (procedure.params, procedure.input, procedure.output) == (None, None, None)
    assert (procedure.input_encoding, procedure.output_encoding, procedure.errors) == (None, None, ())
    assert (subscription.messages, subscription.infos, subscription.subprotocol) == ({}, (), None)


def test_descriptor_is_frozen_and_hashable() -> None:
    descriptor = models.AppBskyActorGetProfile.Main

    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(descriptor, 'nsid', 'com.example.a')  # noqa: B010
    assert {descriptor: 1}[descriptor] == 1
