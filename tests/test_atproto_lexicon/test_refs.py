import typing as t

import pytest
from atproto_lexicon.exceptions import LexiconResolutionError
from atproto_lexicon.models import LexiconDoc
from atproto_lexicon.parser import _PATH_TO_LEXICONS, lexicon_parse, lexicon_parse_dir
from atproto_lexicon.refs import _collect_with_references, find_unresolved_refs


def _doc(nsid: str, defs: t.Dict[str, t.Any]) -> LexiconDoc:
    return lexicon_parse({'lexicon': 1, 'id': nsid, 'defs': defs})


def _object(**properties: t.Any) -> t.Dict[str, t.Any]:
    return {'type': 'object', 'properties': properties}


def test_vendored_lexicons_resolve() -> None:
    assert find_unresolved_refs(lexicon_parse_dir(_PATH_TO_LEXICONS)) == {}


def test_local_refs_resolve_against_own_doc() -> None:
    doc = _doc(
        'com.example.thing',
        {
            'main': _object(view={'type': 'ref', 'ref': '#view'}, self={'type': 'ref', 'ref': 'com.example.thing'}),
            'view': _object(),
        },
    )

    assert find_unresolved_refs([doc]) == {}


def test_missing_def_in_present_doc_is_reported() -> None:
    defs = _doc('com.example.defs', {'view': _object()})
    doc = _doc('com.example.thing', {'main': _object(view={'type': 'ref', 'ref': 'com.example.defs#nope'})})

    assert find_unresolved_refs([defs, doc]) == {'com.example.defs#nope': ['com.example.thing']}


def test_missing_lexicons_are_grouped_by_nsid() -> None:
    first = _doc(
        'com.example.first',
        {
            'main': _object(
                a={'type': 'ref', 'ref': 'com.other.defs#a'},
                b={'type': 'union', 'refs': ['com.other.defs#b', 'com.another.defs']},
            )
        },
    )
    second = _doc('com.example.second', {'main': _object(a={'type': 'ref', 'ref': 'com.other.defs#a'})})

    assert find_unresolved_refs([first, second]) == {
        'com.another.defs': ['com.example.first'],
        'com.other.defs': ['com.example.first', 'com.example.second'],
    }


def test_nested_refs_are_found() -> None:
    doc = _doc(
        'com.example.thing',
        {
            'main': {
                'type': 'procedure',
                'parameters': {
                    'type': 'params',
                    'properties': {'kind': {'type': 'string', 'knownValues': ['plain', 'com.missing.params#token']}},
                },
                'input': {'encoding': 'application/json', 'schema': {'type': 'ref', 'ref': 'com.missing.input'}},
                'output': {
                    'encoding': 'application/json',
                    'schema': _object(
                        items={'type': 'array', 'items': {'type': 'union', 'refs': ['com.missing.array#item']}},
                        nested=_object(deep={'type': 'ref', 'ref': 'com.missing.nested'}),
                    ),
                },
            },
            'kinds': {'type': 'string', 'enum': ['com.missing.enum#value']},
        },
    )
    record = _doc(
        'com.example.record',
        {'main': {'type': 'record', 'key': 'tid', 'record': _object(ref={'type': 'ref', 'ref': 'com.missing.record'})}},
    )
    subscription = _doc(
        'com.example.subscribe',
        {
            'main': {
                'type': 'subscription',
                'message': {'schema': {'type': 'union', 'refs': ['com.missing.message#event']}},
            }
        },
    )

    assert set(find_unresolved_refs([doc, record, subscription])) == {
        'com.missing.array',
        'com.missing.input',
        'com.missing.message',
        'com.missing.nested',
        'com.missing.record',
    }


def _collect(graph: t.Dict[str, t.Set[str]], *roots: str) -> t.Dict[str, t.Set[str]]:
    return _collect_with_references(roots, lambda nsids: [graph[nsid] for nsid in nsids], lambda references: references)


def _chain(length: int) -> t.Dict[str, t.Set[str]]:
    return {f'n{index}': {f'n{index + 1}'} for index in range(length)}


def test_references_are_collected_once() -> None:
    graph = {'a': {'b', 'c'}, 'b': {'a', 'c'}, 'c': set(), 'unused': {'a'}}

    assert _collect(graph, 'a') == {'a': {'b', 'c'}, 'b': {'a', 'c'}, 'c': set()}
    assert _collect(graph) == {}


def test_depth_of_references_is_limited() -> None:
    assert len(_collect({**_chain(64), 'n64': set()}, 'n0')) == 65

    with pytest.raises(LexiconResolutionError, match='deeper than 64 levels, down to n65'):
        _collect(_chain(66), 'n0')


def test_number_of_referenced_lexicons_is_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_lexicon.refs._MAX_REFERENCED_LEXICONS', 2)
    graph: t.Dict[str, t.Set[str]] = {'a': {'x'}, 'b': {'y'}, 'x': set(), 'y': {'z'}, 'z': set()}

    assert len(_collect({**graph, 'y': set()}, 'a', 'b')) == 4
    with pytest.raises(LexiconResolutionError, match='more than 2 others'):
        _collect(graph, 'a', 'b')
