"""The examples of the indexer guide work as they are printed, with events from memory."""

import ast
import asyncio
import importlib
import re
import signal
import sqlite3
import typing as t
from contextlib import closing
from pathlib import Path

import pytest
from atproto_indexer import AccountEvent, AsyncIndexer, HandlerError, Indexer, TapSource
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_repo.sync import RecordEvent, RepoEvent, RepoState

from tests.test_atproto_indexer.harness import ListSource, alice, bob, wait_until

_GUIDE = Path(__file__).parents[2] / 'docs' / 'source' / 'guides' / 'indexer.md'
_EXAMPLES = re.findall(r'```python\n(.*?)```', _GUIDE.read_text(encoding='UTF-8'), re.DOTALL)
_DID = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'


def _run_example(text: str) -> t.Dict[str, t.Any]:
    (example,) = (example for example in _EXAMPLES if text in example)
    namespace: t.Dict[str, t.Any] = {'__name__': 'example'}
    exec(compile(example, str(_GUIDE), 'exec'), namespace)  # noqa: S102
    return namespace


def _handle(indexer: Indexer, *events: RepoEvent) -> None:
    """Run the indexer of an example until the events are handled."""
    indexer._source = ListSource(*events, AccountEvent('did:web:last.test', active=True))
    indexer._dispatcher._delays = []

    @indexer.on_account
    def stop(event: AccountEvent) -> None:
        if event.did == 'did:web:last.test':
            indexer.stop()

    indexer.run()


@pytest.fixture(autouse=True)
def _directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize('example', _EXAMPLES)
def test_names_that_examples_import_exist(example: str) -> None:
    for node in ast.walk(compile(example, str(_GUIDE), 'exec', ast.PyCF_ONLY_AST)):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('atproto'):
            module = importlib.import_module(node.module)
            assert [alias.name for alias in node.names if not hasattr(module, alias.name)] == []


def test_first_indexer() -> None:
    def get_texts() -> t.List[str]:
        with closing(sqlite3.connect('posts.db')) as db:
            return [text for (text,) in db.execute('SELECT text FROM posts ORDER BY text')]

    indexer: Indexer = _run_example('CREATE TABLE')['indexer']
    _handle(indexer, alice('a'), alice('a'), alice('b'), bob('c'), alice('b', action='delete'))
    assert get_texts() == ['a', 'c']

    indexer = _run_example('CREATE TABLE')['indexer']
    _handle(indexer, AccountEvent('did:plc:alice', active=False, status='deleted'))
    assert get_texts() == ['c']


def test_repositories_that_are_not_up_to_date(capsys: pytest.CaptureFixture[str]) -> None:
    example = _run_example('count_waiting')
    example['tracker'].state.save(RepoState(_DID, synchronized=False, reason='gap'), {})
    asyncio.run(example['report']())
    assert capsys.readouterr().out == "{'gap': 1}\n"


def test_tap(monkeypatch: pytest.MonkeyPatch) -> None:
    added: t.List[t.List[str]] = []

    def add_repos(_: TapSource, dids: t.List[str]) -> None:
        added.append(dids)

    monkeypatch.setattr(TapSource, 'add_repos', add_repos)
    assert isinstance(_run_example('add_repos')['indexer'], Indexer)
    assert added == [[_DID]]


def test_failing_function(capsys: pytest.CaptureFixture[str]) -> None:
    def fail(_: object) -> None:
        raise ValueError

    example = _run_example("on_failure='skip'")
    example['indexer'].on('app.bsky.feed.post')(fail)
    _handle(example['indexer'], alice('a'))
    example['report']()
    assert capsys.readouterr().out == '1 events are lost\n'

    indexer: Indexer = _run_example('CREATE TABLE')['indexer']
    indexer.on_delete('app.bsky.feed.post')(fail)
    with pytest.raises(HandlerError):
        _handle(indexer, alice('a', action='delete'))


def test_invalid_records(capsys: pytest.CaptureFixture[str]) -> None:
    class Validator:
        def validate_record(self, record: t.Dict[str, t.Any], **_: object) -> str:
            if not isinstance(record.get('text'), str):
                raise LexiconValidationError('must be a string', 'text')

            return 'valid'

    def note(rkey: str, text: object) -> RecordEvent:
        record = {'$type': 'com.example.note', 'text': text}
        return RecordEvent(_DID, '3kaaaaaaaaa22', 'create', 'com.example.note', rkey, record=record)

    indexer: Indexer = _run_example('LexiconCatalog()')['indexer']
    indexer._dispatcher._validator = t.cast('t.Any', Validator())
    _handle(indexer, note('good', 'hello'), note('bad', 1))

    good, bad = capsys.readouterr().out.splitlines()
    assert good == f'at://{_DID}/com.example.note/good hello'
    assert bad.startswith(f'at://{_DID}/com.example.note/bad ')
    assert 'must be a string' in bad


@pytest.mark.asyncio
async def test_indexer_inside_of_a_server() -> None:
    example = _run_example('@server.lifespan')
    indexer: AsyncIndexer = example['indexer']
    source = ListSource(alice('a'))
    indexer._source = source

    lifespan = example['run_indexer']()
    await lifespan.__anext__()
    await asyncio.to_thread(wait_until, lambda: source.emitted)
    with pytest.raises(StopAsyncIteration):
        await lifespan.__anext__()

    assert source.is_closed


@pytest.mark.asyncio
async def test_failed_indexer_stops_the_server(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    signals: t.List[int] = []
    monkeypatch.setattr(signal, 'raise_signal', signals.append)
    example = _run_example('@server.lifespan')
    indexer: AsyncIndexer = example['indexer']
    indexer._source = ListSource(alice('a'))
    indexer._dispatcher._delays = []

    @indexer.on('app.bsky.feed.post')
    async def fail(_: object) -> None:
        raise ValueError

    lifespan = example['run_indexer']()
    await lifespan.__anext__()
    await asyncio.to_thread(wait_until, lambda: signals)
    with pytest.raises(StopAsyncIteration):
        await lifespan.__anext__()

    assert signals == [signal.SIGTERM]
    assert 'The indexer failed' in caplog.text
