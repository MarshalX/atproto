import base64
import json
import typing as t
from pathlib import Path

import httpx
import pytest
import typing_extensions as te
from atproto_cli import atproto_cli
from atproto_repo._blocks import block_cid
from click.testing import CliRunner, Result

from tests.test_atproto_lexicon.fake_network import (
    COLLECTION,
    DID,
    PDS,
    FakeNetwork,
    Json,
    install,
    object_lexicon,
    record_lexicon,
)

_HANDLE = 'alice.example.com'
_PASSWORD = 'app-password'  # noqa: S105
_NOTE = 'com.example.note'
_DEFS = 'com.example.defs'
_OTHER = 'org.example.other'
_REF: Json = {'defs': {'type': 'ref', 'ref': f'{_DEFS}#main'}}
_NEW: Json = {'new': {'type': 'string'}}


class _Pds(FakeNetwork):
    """Network whose PDS accepts records from the owner of the repository."""

    def __init__(self) -> None:
        super().__init__()
        self.txt[f'_atproto.{_HANDLE}'] = [[f'did={DID}'.encode()]]
        self.txt['_lexicon.example.com'] = [[f'did={DID}'.encode()]]
        self.documents: t.Dict[str, Json] = {}
        self.calls: t.List[t.Tuple[str, Json]] = []
        self.before_write: t.Callable[[], None] = lambda: None

    @te.override
    def put(self, rkey: str, document: Json) -> None:
        super().put(rkey, document)
        self.documents[rkey] = document

    @te.override
    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.method != 'POST':
            return super().handle(request)

        url, _, method = str(request.url).rpartition('/')
        assert url == f'{PDS}/xrpc'
        body: Json = json.loads(request.content)
        self.calls.append((method, body))

        if method == 'com.atproto.server.createSession':
            if body != {'identifier': DID, 'password': _PASSWORD}:
                return httpx.Response(401, json={'error': 'AuthenticationRequired', 'message': 'Wrong password'})
            return httpx.Response(200, json={'did': DID, 'handle': _HANDLE, 'accessJwt': _jwt(), 'refreshJwt': _jwt()})

        assert request.headers['authorization'] == f'Bearer {_jwt()}'
        assert (body['repo'], body['collection']) == (DID, COLLECTION)
        return self._write(method, body)

    def _write(self, method: str, body: Json) -> httpx.Response:
        self.before_write()
        rkey = body['rkey']
        if method == 'com.atproto.repo.createRecord':
            assert rkey not in self.records
        else:
            assert method == 'com.atproto.repo.putRecord'
            if body['swapRecord'] != str(block_cid(self.documents[rkey])):
                return httpx.Response(400, json={'error': 'InvalidSwap', 'message': 'Record was changed'})

        self.put(rkey, body['record'])
        return httpx.Response(
            200, json={'uri': f'at://{DID}/{COLLECTION}/{rkey}', 'cid': str(block_cid(body['record']))}
        )


def _jwt() -> str:
    payload = base64.urlsafe_b64encode(json.dumps({'exp': 4_102_444_800}).encode()).decode().rstrip('=')
    return f'e30.{payload}.sig'


@pytest.fixture
def pds(monkeypatch: pytest.MonkeyPatch) -> _Pds:
    pds = _Pds()
    install(pds, monkeypatch)
    monkeypatch.setenv('ATP_USERNAME', _HANDLE)
    monkeypatch.setenv('ATP_PASSWORD', _PASSWORD)
    return pds


@pytest.fixture
def directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / 'lexicons'
    directory.mkdir()
    return directory


def _add(directory: Path, *documents: Json) -> None:
    for document in documents:
        path = directory.joinpath(*document['id'].split('.')).with_suffix('.json')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({key: value for key, value in document.items() if key != '$type'}))


def _publish(*args: str, answers: str = '') -> Result:
    return CliRunner().invoke(atproto_cli, ['lex', 'publish', *args], input=answers)


def test_new_and_changed_lexicons_are_published(pds: _Pds, directory: Path) -> None:
    old = object_lexicon(_DEFS)
    pds.put(_DEFS, old)
    pds.put('com.example.same', object_lexicon('com.example.same'))
    new = [record_lexicon(_NOTE, _REF), object_lexicon(_DEFS, _NEW)]
    _add(directory, *new, object_lexicon('com.example.same'), object_lexicon(_OTHER))

    result = _publish(answers='y\n')

    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    assert lines[0] == f'Skipping example.org: _lexicon.example.org does not name {DID}'
    assert lines[1] == f'change {_DEFS}'
    assert '+          "type": "string"' in lines
    assert f'create {_NOTE}' in lines
    assert lines[-2:] == [f'Published {_DEFS}', f'Published {_NOTE}']

    assert [method.rpartition('.')[2] for method, _ in pds.calls] == ['createSession', 'putRecord', 'createRecord']
    assert pds.calls[1][1]['swapRecord'] == str(block_cid(old))
    assert (pds.documents[_NOTE], pds.documents[_DEFS]) == tuple(new)

    pds.calls.clear()
    result = _publish()
    assert (result.exit_code, result.output.splitlines()[-1]) == (0, 'Nothing to publish')
    assert pds.calls == []


def test_nothing_is_sent_without_consent(pds: _Pds, directory: Path) -> None:
    _add(directory, object_lexicon(_DEFS))

    for answers in ('n\n', ''):
        result = _publish(answers=answers)
        assert result.exit_code == 1
        assert f'Publish 1 lexicons to {DID}?' in result.output

    assert pds.calls == []


def test_password_is_asked_for_and_not_shown(pds: _Pds, directory: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('ATP_PASSWORD')
    _add(directory, object_lexicon(_DEFS))

    result = _publish('--yes', '--username', DID, answers=f'{_PASSWORD}\n')

    assert result.exit_code == 0, result.output
    assert _PASSWORD not in result.output
    assert _DEFS in pds.documents


def test_wrong_password(pds: _Pds, directory: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('ATP_PASSWORD', 'wrong')
    _add(directory, object_lexicon(_DEFS))

    result = _publish('--yes')

    assert result.exit_code == 1
    assert 'Error: 401 AuthenticationRequired: Wrong password' in result.output
    assert pds.documents == {}


def test_only_selected_lexicons_are_published(pds: _Pds, directory: Path) -> None:
    _add(directory, object_lexicon(_DEFS), object_lexicon('com.example.draft'))

    assert _publish('--yes', '*.defs').exit_code == 0
    assert list(pds.documents) == [_DEFS]

    result = _publish('--yes', '*.defs', '*.typo')
    assert (result.exit_code, result.output) == (1, 'Error: No lexicon matches *.typo\n')


@pytest.mark.parametrize('txt', [None, 'did=did:plc:aaaaaaaaaaaaaaaaaaaaaaaa'])
def test_authority_must_name_the_account(pds: _Pds, directory: Path, txt: t.Optional[str]) -> None:
    del pds.txt['_lexicon.example.com']
    if txt is not None:
        pds.txt['_lexicon.example.com'] = [[txt.encode()]]
    _add(directory, object_lexicon(_DEFS))

    result = _publish('--yes', _DEFS)
    assert (result.exit_code, result.output) == (1, f'Error: DNS does not name {DID} for example.com\n')
    assert _publish('--yes').exit_code == 0
    assert pds.calls == []


@pytest.mark.parametrize('properties', [_REF, {'text': {'type': 'ref', 'ref': '#missing'}}, {'text': {'type': 'nope'}}])
def test_invalid_lexicon_is_not_published(pds: _Pds, directory: Path, properties: Json) -> None:
    _add(directory, object_lexicon(_DEFS + 'x'), record_lexicon(_NOTE, properties))

    result = _publish('--yes')

    assert result.exit_code == 1
    assert result.output.startswith('Error: ')
    assert pds.calls == []


def test_reference_may_point_to_the_network(pds: _Pds, directory: Path) -> None:
    pds.publish(object_lexicon(_OTHER))
    pds.txt['_lexicon.example.com'] = [[f'did={DID}'.encode()]]
    _add(directory, record_lexicon(_NOTE, {'other': {'type': 'ref', 'ref': _OTHER}}))

    result = _publish('--yes')

    assert result.exit_code == 0, result.output
    assert _NOTE in pds.documents


def test_endless_references(pds: _Pds, directory: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_lexicon.refs._MAX_REFERENCE_DEPTH', 3)
    for index in range(6):
        pds.publish(object_lexicon(f'org.chain.n{index}', {'x': {'type': 'ref', 'ref': f'org.chain.n{index + 1}'}}))
    pds.txt['_lexicon.example.com'] = [[f'did={DID}'.encode()]]
    _add(directory, record_lexicon(_NOTE, {'other': {'type': 'ref', 'ref': 'org.chain.n0'}}))

    result = _publish('--yes')

    assert result.exit_code == 1
    assert 'deeper than 3 levels' in result.output
    assert pds.calls == []


def test_broken_published_lexicon_can_be_replaced(pds: _Pds, directory: Path) -> None:
    pds.put(_DEFS, {'$type': COLLECTION, 'lexicon': 1})
    _add(directory, object_lexicon(_DEFS))

    assert _publish('--yes').exit_code == 0
    assert pds.documents[_DEFS] == object_lexicon(_DEFS)


def test_change_of_somebody_else_is_not_overwritten(pds: _Pds, directory: Path) -> None:
    pds.put(_DEFS, object_lexicon(_DEFS))
    _add(directory, object_lexicon(_DEFS, _NEW))
    other = object_lexicon(_DEFS, {'other': {'type': 'string'}})
    pds.before_write = lambda: pds.put(_DEFS, other)

    result = _publish('--yes')

    assert result.exit_code == 1
    assert 'InvalidSwap' in result.output
    assert pds.documents[_DEFS] == other


def test_password_needs_https(pds: _Pds, directory: Path) -> None:
    pds.pds = 'http://pds.example.com'
    _add(directory, object_lexicon(_DEFS))

    result = _publish('--yes')

    assert (result.exit_code, result.output) == (1, f'Error: {DID} has no PDS with an HTTPS address\n')
    assert pds.calls == []
