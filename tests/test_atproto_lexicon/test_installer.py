import json
import os
import typing as t
from pathlib import Path

import httpx
import pytest
from atproto_cli import atproto_cli
from atproto_lexicon._installer import LexiconInstaller
from atproto_lexicon._manifest import (
    DirectoryResolverConfig,
    LexiconManifest,
    LexiconManifestError,
    is_responsible,
    read_manifest,
)
from atproto_lexicon.exceptions import LexiconResolutionError
from click.testing import CliRunner, Result

from tests.test_atproto_lexicon.fake_network import DID, FakeNetwork, Json, install, object_lexicon, record_lexicon

_NOTE = 'com.example.note'
_DEFS = 'com.example.defs'
_OTHER = 'org.example.other'
_NO_OPTIONS: Json = {}
_NO_LEXICONS: t.List[str] = []
_REF: Json = {'defs': {'type': 'ref', 'ref': f'{_DEFS}#main'}}
_BASE = 'https://lexicons.example.com/main'
_UPSTREAM_LEXICONS = Path(__file__).parent.parent.parent / 'lexicons'


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> FakeNetwork:
    network = FakeNetwork()
    install(network, monkeypatch)
    return network


class _Project:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.manifest_path = root / 'lexicons.json'
        self.lexicon_dir = root / 'lexicons'

    def install(self, *additions: str, locked: bool = False) -> t.List[str]:
        return LexiconInstaller(self.manifest_path, self.lexicon_dir).install(additions, locked=locked)

    def update(self, *include: t.Sequence[str], exclude: t.Sequence[str] = ()) -> t.List[str]:
        return LexiconInstaller(self.manifest_path, self.lexicon_dir).update(*include, exclude=exclude)

    def get_status(self) -> t.Dict[str, str]:
        statuses = LexiconInstaller(self.manifest_path, self.lexicon_dir).get_status()
        return {status.nsid: status.state for status in statuses}

    def configure(self, *resolvers: Json, lexicons: t.Sequence[str] = (), **other: t.Any) -> None:
        manifest = {'version': 2, 'resolvers': resolvers, 'lexicons': lexicons, 'resolutions': _NO_OPTIONS, **other}
        self.manifest_path.write_text(json.dumps(manifest))

    def read(self) -> Json:
        manifest: Json = json.loads(self.manifest_path.read_text())
        return manifest

    def path(self, nsid: str) -> Path:
        return self.lexicon_dir.joinpath(*nsid.split('.')).with_suffix('.json')

    def files(self) -> t.Dict[str, bytes]:
        return {str(path): path.read_bytes() for path in sorted(self.root.rglob('*')) if path.is_file()}


@pytest.fixture
def project(tmp_path: Path) -> _Project:
    root = tmp_path / 'project'
    root.mkdir()
    return _Project(root)


def _write(path: Path, document: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document))


def test_install_from_network(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE, _REF), object_lexicon(_DEFS))

    assert project.install(_NOTE) == [_DEFS, _NOTE]

    manifest = project.read()
    assert list(manifest) == ['version', 'lexicons', 'resolutions']
    assert manifest['version'] == 2
    assert manifest['lexicons'] == [_NOTE]
    assert list(manifest['resolutions']) == [_DEFS, _NOTE]
    assert manifest['resolutions'][_NOTE]['uri'] == f'at://{DID}/com.atproto.lexicon.schema/{_NOTE}'
    assert json.loads(project.path(_NOTE).read_text()) == record_lexicon(_NOTE, _REF)
    assert project.get_status() == {_DEFS: 'installed', _NOTE: 'installed'}


def test_installed_lexicons_need_no_network(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE))
    project.install(_NOTE)
    files = project.files()
    network.publish(record_lexicon(_NOTE, {'text': {'type': 'string'}}))

    project.install()
    project.install(locked=True)

    assert network.fetched == [_NOTE]
    assert project.files() == files

    project.install(_NOTE)
    assert network.fetched == [_NOTE, _NOTE]
    assert project.files() != files


def test_missing_files_are_restored(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE))
    project.install(_NOTE)
    files = project.files()
    project.path(_NOTE).unlink()

    assert project.get_status() == {_NOTE: 'missing'}
    project.install(locked=True)
    assert project.files() == files


def test_locked_install_refuses_another_version(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE))
    project.install(_NOTE)
    project.path(_NOTE).unlink()
    network.publish(record_lexicon(_NOTE, {'text': {'type': 'string'}}))
    files = project.files()

    with pytest.raises(LexiconManifestError, match=f'out of date: {_NOTE}'):
        project.install(locked=True)
    assert project.files() == files


def test_nothing_changes_if_one_lexicon_fails(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE, _REF))

    with pytest.raises(LexiconResolutionError, match=_DEFS):
        project.install(_NOTE)
    assert project.files() == {}


def test_endless_references(network: FakeNetwork, project: _Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('atproto_lexicon.refs._MAX_REFERENCE_DEPTH', 3)
    for index in range(6):
        network.publish(object_lexicon(f'org.chain.n{index}', {'x': {'type': 'ref', 'ref': f'org.chain.n{index + 1}'}}))

    with pytest.raises(LexiconResolutionError, match='deeper than 3 levels'):
        project.install('org.chain.n0')

    assert len(network.fetched) == 4
    assert project.files() == {}


@pytest.mark.parametrize('reference', ['../../../evil', '/etc/evil.x.y', 'a.b'])
def test_reference_must_be_an_nsid(network: FakeNetwork, project: _Project, reference: str) -> None:
    network.publish(record_lexicon(_NOTE, {'defs': {'type': 'ref', 'ref': f'{reference}#main'}}))

    with pytest.raises(Exception, match=r'NSID|segments|character|Not a lexicon'):
        project.install(_NOTE)
    assert project.files() == {}


@pytest.mark.parametrize('content', ['', '{}', json.dumps(record_lexicon(_NOTE, {'old': {'type': 'string'}}))])
def test_locked_file_with_other_content_is_restored(network: FakeNetwork, project: _Project, content: str) -> None:
    network.publish(record_lexicon(_NOTE))
    project.install(_NOTE)
    files = project.files()
    project.path(_NOTE).write_text(content)

    assert project.get_status() == {_NOTE: 'changed'}
    project.install(locked=True)
    assert project.files() == files


def test_file_from_elsewhere_is_kept(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE), object_lexicon(_DEFS))
    _write(project.path(_OTHER), record_lexicon(_OTHER))
    _write(project.path(_DEFS), object_lexicon(_DEFS, {'mine': {'type': 'string'}}))

    project.install(_NOTE)

    files = project.files()
    assert project.get_status() == {_NOTE: 'installed', _OTHER: 'not in the manifest', _DEFS: 'not in the manifest'}
    with pytest.raises(LexiconManifestError, match='is not from the manifest'):
        project.install(_DEFS)
    assert project.files() == files


def test_unneeded_lexicons_are_removed(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE, _REF), object_lexicon(_DEFS))
    project.install(_NOTE)
    network.publish(record_lexicon(_NOTE))

    assert project.install(_NOTE) == [_NOTE]
    assert not project.path(_DEFS).exists()
    assert list(project.read()['resolutions']) == [_NOTE]


def test_failed_write_keeps_the_old_file(
    network: FakeNetwork, project: _Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    network.publish(record_lexicon(_NOTE))
    project.install(_NOTE)
    old = project.files()
    network.put(_NOTE, record_lexicon(_NOTE, {'new': {'type': 'string'}}))

    replace = os.replace
    for failing in (project.path(_NOTE), project.manifest_path):

        def fail(source: Path, target: Path, failing: Path = failing) -> None:
            if target == failing:
                raise OSError('disk is full')
            replace(source, target)

        monkeypatch.setattr(os, 'replace', fail)
        with pytest.raises(OSError, match='disk is full'):
            project.update()

        files = project.files()
        assert files.keys() == old.keys()
        assert files[str(failing)] == old[str(failing)]


def test_linked_manifest_stays_a_link(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE))
    target = project.root / 'shared.json'
    project.manifest_path.symlink_to(target)

    project.install(_NOTE)

    assert project.manifest_path.is_symlink()
    assert json.loads(target.read_text())['lexicons'] == [_NOTE]


def test_deeply_nested_manifest(project: _Project) -> None:
    project.manifest_path.write_text('[' * 200_000)

    with pytest.raises(LexiconManifestError, match='Can not read'):
        project.install()


def test_update(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE, _REF), object_lexicon(_DEFS), object_lexicon(_OTHER))
    project.install(_NOTE, _OTHER)
    old = project.read()
    network.put(_NOTE, record_lexicon(_NOTE, {**_REF, 'new': {'type': 'string'}}))
    network.put(_DEFS, object_lexicon(_DEFS, {'new': {'type': 'string'}}))
    network.put(_OTHER, object_lexicon(_OTHER, {'new': {'type': 'string'}}))
    network.fetched.clear()

    assert project.update(['com.example.*'], exclude=['*.note']) == [_DEFS, _NOTE, _OTHER]

    assert network.fetched == [_DEFS]
    new = project.read()
    assert new['lexicons'] == [_NOTE, _OTHER]
    assert {nsid for nsid in new['resolutions'] if new['resolutions'][nsid] != old['resolutions'][nsid]} == {_DEFS}
    assert 'new' in project.path(_DEFS).read_text()

    project.update()
    assert set(network.fetched) == {_NOTE, _DEFS, _OTHER}
    assert set(project.get_status().values()) == {'installed'}


@pytest.mark.parametrize('can_link', [True, False])
def test_directory_resolver(
    network: FakeNetwork, project: _Project, monkeypatch: pytest.MonkeyPatch, can_link: bool
) -> None:
    if not can_link:

        def refuse(*_: t.Any) -> t.NoReturn:
            raise OSError

        monkeypatch.setattr(Path, 'symlink_to', refuse)

    source = project.root.parent / 'shared' / 'com' / 'example' / 'note.json'
    _write(source, record_lexicon(_NOTE))
    project.configure({'type': 'directory', 'path': '../shared'}, lexicons=[_NOTE])

    project.install()

    installed = project.path(_NOTE)
    assert installed.is_symlink() == can_link
    if can_link:
        assert not os.path.isabs(os.readlink(installed))
    assert installed.read_text() == source.read_text()
    assert project.read()['resolutions'][_NOTE]['uri'] == 'file://../shared/com/example/note.json'
    assert network.urls == []

    _write(source, record_lexicon(_NOTE, {'text': {'type': 'string'}}))
    with pytest.raises(LexiconManifestError, match='out of date'):
        project.install(locked=True)
    project.install()
    assert installed.read_text() == source.read_text()
    assert project.get_status() == {_NOTE: 'installed'}


def test_lexicon_in_its_own_place(network: FakeNetwork, project: _Project) -> None:
    _write(project.path(_NOTE), record_lexicon(_NOTE))
    before = project.path(_NOTE).read_bytes()
    project.configure({'type': 'directory', 'path': './lexicons'}, lexicons=[_NOTE])

    project.install()
    assert project.read()['resolutions'][_NOTE]['uri'] == 'file://./lexicons/com/example/note.json'

    network.publish(record_lexicon(_NOTE, {'text': {'type': 'string'}}))
    project.configure(lexicons=[_NOTE], resolutions=project.read()['resolutions'])
    with pytest.raises(LexiconManifestError, match='is not from the manifest'):
        project.install(_NOTE)

    project.manifest_path.write_text(json.dumps({**project.read(), 'lexicons': []}))
    project.install()
    assert project.read()['resolutions'] == {}
    assert project.path(_NOTE).read_bytes() == before
    assert not project.path(_NOTE).is_symlink()


def test_network_lexicon_does_not_overwrite_a_linked_source(network: FakeNetwork, project: _Project) -> None:
    source = project.root.parent / 'shared' / 'com' / 'example' / 'note.json'
    _write(source, record_lexicon(_NOTE))
    before = source.read_bytes()
    project.configure({'type': 'directory', 'path': '../shared'}, lexicons=[_NOTE])
    project.install()

    network.publish(record_lexicon(_NOTE, {'text': {'type': 'string'}}))
    project.configure(lexicons=[_NOTE], resolutions=project.read()['resolutions'])
    project.install(_NOTE)

    assert source.read_bytes() == before
    assert not project.path(_NOTE).is_symlink()


def test_http_resolver(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_OTHER))
    url = f'{_BASE}/com/example/note.json'
    network.pages = {
        url: httpx.Response(200, json=record_lexicon(_NOTE)),
        f'{_BASE}/org/example/other.json': httpx.Response(404),
    }

    for base in (_BASE, f'{_BASE}/'):
        project.configure({'type': 'http', 'base': base}, lexicons=[_NOTE, _OTHER])
        project.install()
        resolutions = project.read()['resolutions']
        assert resolutions[_NOTE]['uri'] == url
        assert resolutions[_OTHER]['uri'].startswith('at://')


@pytest.mark.parametrize(
    'response', [httpx.Response(302), httpx.Response(500), httpx.Response(200, text='<html>'), httpx.Response(403)]
)
def test_http_resolver_failure_is_not_absence(
    network: FakeNetwork, project: _Project, response: httpx.Response
) -> None:
    network.publish(record_lexicon(_NOTE))
    network.pages = {f'{_BASE}/com/example/note.json': response}
    project.configure({'type': 'http', 'base': _BASE}, lexicons=[_NOTE])

    with pytest.raises(LexiconResolutionError, match='Can not get lexicon'):
        project.install()


@pytest.mark.parametrize('repo', [DID, 'alice.example.com'])
def test_repo_resolver(network: FakeNetwork, project: _Project, repo: str) -> None:
    network.pages = {'https://alice.example.com/.well-known/atproto-did': httpx.Response(200, text=DID)}
    network.publish(record_lexicon(_NOTE), record_lexicon(_OTHER))
    network.remove(_OTHER)
    network.txt.clear()
    project.configure({'type': 'repo', 'repo': repo}, lexicons=[_NOTE])

    project.install()
    assert project.read()['resolutions'][_NOTE]['uri'].startswith(f'at://{DID}/')

    with pytest.raises(LexiconResolutionError, match=f'Can not resolve lexicon {_OTHER}'):
        project.install(_OTHER)


def test_first_responsible_resolver_wins(network: FakeNetwork, project: _Project) -> None:
    first, second = {'a': {'type': 'string'}}, {'b': {'type': 'string'}}
    _write(project.root / 'first/com/example/note.json', record_lexicon(_NOTE, first))
    _write(project.root / 'second/com/example/note.json', record_lexicon(_NOTE, second))
    resolver: Json = {'type': 'directory', 'path': './first'}
    fallback: Json = {'type': 'directory', 'path': './second'}

    for options, expected in (
        (_NO_OPTIONS, 'first'),
        ({'include': ['com.*.note']}, 'first'),
        ({'include': ['org.example.*']}, 'second'),
        ({'include': ['com.*'], 'exclude': ['*.note']}, 'second'),
    ):
        project.configure({**resolver, **options}, fallback, lexicons=[_NOTE])
        project.install()
        assert project.read()['resolutions'][_NOTE]['uri'] == f'file://./{expected}/com/example/note.json'


def test_included_lexicon_must_exist(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE))
    (project.root / 'own').mkdir()
    resolver: Json = {'type': 'directory', 'path': './own', 'include': ['com.example.*']}

    project.configure(resolver, lexicons=[_NOTE])
    with pytest.raises(LexiconResolutionError, match='does not have it'):
        project.install()

    project.configure({**resolver, 'exclude': []}, lexicons=[_NOTE])
    assert project.install() == [_NOTE]


def test_directory_of_resolver_must_exist(project: _Project) -> None:
    project.configure({'type': 'directory', 'path': './nowhere'}, lexicons=[_NOTE])

    with pytest.raises(LexiconManifestError, match='does not exist'):
        project.install()


def test_space_needs_its_collections(network: FakeNetwork, project: _Project) -> None:
    space: Json = {'type': 'space', 'key': 'any', 'collections': [_NOTE]}
    network.publish({**record_lexicon(_OTHER), 'defs': {'main': space}}, record_lexicon(_NOTE))

    assert project.install(_OTHER) == [_NOTE, _OTHER]


def test_version_1_is_upgraded(network: FakeNetwork, project: _Project) -> None:
    network.publish(record_lexicon(_NOTE))
    project.install(_NOTE)
    current = project.read()
    project.manifest_path.write_text(json.dumps({**current, 'version': 1}))

    with pytest.raises(LexiconManifestError, match='old version 1'):
        project.install(locked=True)
    project.install()
    assert project.read() == current


def test_manifest_is_written_in_order() -> None:
    resolvers = [
        {'type': 'http', 'base': 'https://b.example.com', 'include': _NO_LEXICONS},
        {'type': 'http', 'base': 'https://a.example.com', 'exclude': ['com.*'], 'comment': 'kept'},
        {'type': 'repo', 'repo': 'alice.example.com', 'include': ['org.*']},
    ]
    manifest = LexiconManifest.model_validate(
        {'version': 2, 'resolvers': resolvers, 'lexicons': [_OTHER, _NOTE], 'resolutions': {}}
    ).upgrade()

    dumped = manifest.model_dump(exclude_none=True)
    assert dumped['lexicons'] == [_NOTE, _OTHER]
    assert [list(resolver.items()) for resolver in dumped['resolvers']] == [
        list(resolver.items()) for resolver in resolvers[1:]
    ]


@pytest.mark.parametrize(
    'change',
    [
        {'version': 3},
        {'lexicons': ['no nsid']},
        {'resolvers': [{'type': 'ftp'}]},
        {'resolvers': [{'type': 'directory', 'path': '/absolute'}]},
        {'resolvers': [{'type': 'http', 'base': 'http://example.com'}]},
        {'resolvers': [{'type': 'repo', 'repo': 'x'}]},
        {'resolutions': {_NOTE: {'uri': 'file:///etc/passwd', 'cid': 'bafyreihaxwopec5q'}}},
        {'resolutions': {_NOTE: {'uri': 'nonsense', 'cid': 'bafyreihaxwopec5q'}}},
        {'resolutions': {'../../x': {'uri': 'https://example.com', 'cid': 'bafyreihaxwopec5q'}}},
    ],
)
def test_invalid_manifest(project: _Project, change: Json) -> None:
    project.configure(**change) if 'resolvers' not in change else project.configure(*change['resolvers'])

    with pytest.raises(LexiconManifestError, match='Can not read'):
        read_manifest(project.manifest_path)


def test_patterns() -> None:
    config = DirectoryResolverConfig(type='directory', path='./x', include=['com.example.*', 'org.example.one'])

    assert is_responsible(config, 'com.example.a.b')
    assert is_responsible(config, 'org.example.one')
    assert not is_responsible(config, 'com.example')
    assert not is_responsible(config, 'comXexample.a')
    assert not is_responsible(config, 'org.example.one.more')


def test_lexicons_of_the_sdk(project: _Project) -> None:
    """The CID is one that the reference implementation wrote for the same document."""
    path = _UPSTREAM_LEXICONS / 'com.atproto.repo.strongRef.json'
    _write(project.root / 'own/com/atproto/repo/strongRef.json', json.loads(path.read_text()))
    project.configure({'type': 'directory', 'path': './own'}, lexicons=['com.atproto.repo.strongRef'])

    project.install()

    resolution = project.read()['resolutions']['com.atproto.repo.strongRef']
    assert resolution['cid'] == 'bafyreifbx7dk2lqddlzbar7n5sihedkz5b5ganyrbpcme7yyah65iv62ce'


def _run(project: _Project, monkeypatch: pytest.MonkeyPatch, *args: str) -> Result:
    monkeypatch.chdir(project.root)
    return CliRunner().invoke(atproto_cli, ['lex', *args])


def test_cli(network: FakeNetwork, project: _Project, monkeypatch: pytest.MonkeyPatch) -> None:
    network.publish(record_lexicon(_NOTE, _REF), object_lexicon(_DEFS))

    result = _run(project, monkeypatch, 'install', _NOTE)
    assert (result.exit_code, result.output) == (0, 'Done! 2 lexicons in lexicons\n')
    assert _run(project, monkeypatch, 'install', '--ci').exit_code == 0

    result = _run(project, monkeypatch, 'status')
    assert (result.exit_code, result.output) == (0, '2 lexicons are installed as locked\n')

    network.put(_DEFS, object_lexicon(_DEFS, {'new': {'type': 'string'}}))
    assert _run(project, monkeypatch, 'update', '--exclude', _DEFS).exit_code == 0
    assert 'new' not in project.path(_DEFS).read_text()
    result = _run(project, monkeypatch, 'update')
    assert (result.exit_code, result.output) == (0, 'Done! 2 lexicons in lexicons\n')
    assert 'new' in project.path(_DEFS).read_text()

    project.path(_DEFS).unlink()
    result = _run(project, monkeypatch, 'status')
    assert (result.exit_code, result.output) == (1, f'{_DEFS}: missing\n1 lexicons are installed as locked\n')

    network.fail(httpx.Response(500))
    result = _run(project, monkeypatch, 'install')
    assert result.exit_code == 1
    assert result.output.startswith(f'Error: Can not resolve lexicon {_DEFS}')


@pytest.mark.parametrize(
    'args', [('install',), ('install', '--ci'), ('install', '--ci', _NOTE), ('update',), ('status',)]
)
def test_cli_usage(project: _Project, monkeypatch: pytest.MonkeyPatch, args: t.Tuple[str, ...]) -> None:
    result = _run(project, monkeypatch, *args)

    assert result.exit_code == 2
    assert project.files() == {}
