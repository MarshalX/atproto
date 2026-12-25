"""The examples of the labeler guide work as they are printed."""

import ast
import importlib
import json
import re
import typing as t
from pathlib import Path
from types import SimpleNamespace

import atproto
import pytest
from atproto_client import models
from atproto_client.exceptions import BadRequestError
from atproto_core.did_doc import DidDocument
from atproto_crypto.jwk import generate_p256_jwk, load_private_jwk
from atproto_server import AsyncXrpcServer, Context, XrpcServer
from atproto_server.labels import AsyncLabeler, MemoryLabelStore, SQLiteLabelStore, verify_label
from atproto_testing import Identities, subscribe, test_client

from tests.test_atproto_server.helpers import returning

_GUIDE = Path(__file__).parents[2] / 'docs' / 'source' / 'guides' / 'labelers.md'
_EXAMPLES = re.findall(r'```python\n(.*?)```', _GUIDE.read_text(encoding='UTF-8'), re.DOTALL)

_DID = 'did:plc:abc'
_POST = 'at://did:plc:bob/app.bsky.feed.post/3kaaaaaaaaa22'


def _run_example(text: str, **names: object) -> t.Dict[str, t.Any]:
    (example,) = (example for example in _EXAMPLES if text in example)
    namespace: t.Dict[str, t.Any] = {'__name__': 'example', **names}
    exec(compile(example, str(_GUIDE), 'exec'), namespace)  # noqa: S102
    return namespace


@pytest.fixture(autouse=True)
def _environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv('LABELER_KEY', json.dumps(generate_p256_jwk()))
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize('example', _EXAMPLES)
def test_names_that_examples_import_exist(example: str) -> None:
    for node in ast.walk(compile(example, str(_GUIDE), 'exec', ast.PyCF_ONLY_AST)):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('atproto'):
            module = importlib.import_module(node.module)
            assert [alias.name for alias in node.names if not hasattr(module, alias.name)] == []


def test_key(capsys: pytest.CaptureFixture[str]) -> None:
    _run_example('generate_p256_jwk())')
    load_private_jwk(json.loads(capsys.readouterr().out))


@pytest.mark.asyncio
async def test_labels() -> None:
    guide = _run_example('app = server.asgi()')
    labeler: AsyncLabeler = guide['labeler']
    server: AsyncXrpcServer[None] = guide['server']

    await _run_example("'spam', expires_at=", labeler=labeler)['moderate']()
    await _run_example('labeler.negate(', labeler=labeler)['forgive']()

    response = await test_client(server).com.atproto.label.query_labels({'uri_patterns': ['*']})
    post, account = response.labels
    assert (post.uri, post.neg) == (_POST, None)
    assert (account.uri, account.neg) == ('did:plc:bob', True)
    assert verify_label(post, labeler.did_key)

    messages = subscribe(server, models.ComAtprotoLabelSubscribeLabels, {'cursor': 0})
    message = await messages.__anext__()
    await messages.aclose()
    assert isinstance(message, models.ComAtprotoLabelSubscribeLabels.Labels)
    assert message.labels == [post]


@pytest.mark.asyncio
async def test_reports() -> None:
    queue: t.List[t.Dict[str, object]] = []

    async def add_to_queue(**report: object) -> int:
        queue.append(report)
        return len(queue)

    labeler = AsyncLabeler(_DID, load_private_jwk(generate_p256_jwk()), MemoryLabelStore())
    _run_example('@labeler.create_report', labeler=labeler, add_to_queue=add_to_queue)
    server = AsyncXrpcServer()
    server.include(labeler)

    bob = Identities().create('bob.test')
    subject = models.ComAtprotoRepoStrongRef.Main(
        uri=_POST, cid='bafyreidimyfc6njtlzvuesnhzalaj7z6lfz5sysbgb6btlehycuwswp2ha'
    )
    report = models.ComAtprotoModerationCreateReport.Data(
        reason_type='com.atproto.moderation.defs#reasonSpam', subject=subject, reason='ads'
    )
    response = await test_client(server, as_=bob).com.atproto.moderation.create_report(report)
    assert response.id == 1
    assert queue == [{'reporter': bob.did, 'uri': _POST, 'reason': 'ads'}]

    report.subject = models.ComAtprotoAdminDefs.RepoRef(did='did:plc:eve')
    with pytest.raises(BadRequestError, match='Only records'):
        await test_client(server, as_=bob).com.atproto.moderation.create_report(report)


class _Pds:
    """Server of the account that the examples log in to."""

    def __init__(self) -> None:
        self.calls: t.List[t.Any] = []
        self.server = XrpcServer()
        self.server.add(models.ComAtprotoIdentityGetRecommendedDidCredentials, self._recommend)
        self.server.add(models.ComAtprotoIdentityRequestPlcOperationSignature, self._request)
        self.server.add(models.ComAtprotoIdentitySignPlcOperation, self._sign)
        self.server.add(models.ComAtprotoIdentitySubmitPlcOperation, self._submit)
        self.server.add(models.ComAtprotoRepoPutRecord, self._put_record)

    def create_client(self) -> t.Any:
        client: t.Any = test_client(self.server)
        client.login = returning(None)
        client.me = SimpleNamespace(did=_DID)
        return client

    def _recommend(self, ctx: Context[None]) -> models.ComAtprotoIdentityGetRecommendedDidCredentials.Response:
        return models.ComAtprotoIdentityGetRecommendedDidCredentials.Response.model_validate(
            {'verificationMethods': {'atproto': 'did:key:account'}, 'services': {'atproto_pds': {'type': 'Pds'}}}
        )

    def _request(self, ctx: Context[None]) -> None:
        self.calls.append('request')

    def _sign(
        self, data: models.ComAtprotoIdentitySignPlcOperation.Data, ctx: Context[None]
    ) -> models.ComAtprotoIdentitySignPlcOperation.Response:
        operation = data.model_dump(by_alias=True, exclude_none=True)
        return models.ComAtprotoIdentitySignPlcOperation.Response.model_validate({'operation': operation})

    def _submit(self, data: models.ComAtprotoIdentitySubmitPlcOperation.Data, ctx: Context[None]) -> None:
        self.calls.append(data.model_dump(by_alias=True)['operation'])

    def _put_record(
        self, data: models.ComAtprotoRepoPutRecord.Data, ctx: Context[None]
    ) -> models.ComAtprotoRepoPutRecord.Response:
        self.calls.append(data)
        return models.ComAtprotoRepoPutRecord.Response(
            uri=f'at://{_DID}/{data.collection}/{data.rkey}',
            cid='bafyreidimyfc6njtlzvuesnhzalaj7z6lfz5sysbgb6btlehycuwswp2ha',
        )


def test_did_document_and_record(monkeypatch: pytest.MonkeyPatch) -> None:
    pds = _Pds()
    monkeypatch.setattr(atproto, 'Client', pds.create_client)
    labeler = SimpleNamespace(did_key='did:key:labels')
    code = 'ABCDE-FGHIJ'

    guide = _run_example('sign_plc_operation', labeler=labeler, input=returning(code))
    requested, operation = pds.calls
    assert requested == 'request'
    assert operation['token'] == code
    assert operation['verificationMethods'] == {'atproto': 'did:key:account', 'atproto_label': 'did:key:labels'}
    assert operation['services']['atproto_pds'] == {'type': 'Pds'}
    assert operation['services']['atproto_labeler']['type'] == 'AtprotoLabeler'

    _run_example('put_record', client=guide['client'])
    record = pds.calls[-1]
    assert (record.collection, record.rkey) == ('app.bsky.labeler.service', 'self')


@pytest.mark.asyncio
async def test_verification(monkeypatch: pytest.MonkeyPatch) -> None:
    labeler = AsyncLabeler(_DID, load_private_jwk(generate_p256_jwk()), MemoryLabelStore())
    label = await labeler.create(_POST, 'spam')
    key = {'type': 'Multikey', 'controller': _DID, 'publicKeyMultibase': labeler.did_key[len('did:key:') :]}
    document = DidDocument.from_dict({'id': _DID, 'verificationMethod': [{'id': f'{_DID}#atproto_label', **key}]})

    guide = _run_example('IdResolver()')
    monkeypatch.setattr(guide['resolver'].did, 'resolve', {_DID: document}.get)
    assert guide['is_authentic'](label)
    assert not guide['is_authentic'](label.model_copy(update={'val': 'other'}))
    assert not guide['is_authentic'](label.model_copy(update={'src': 'did:plc:other'}))


def test_labeler_without_asyncio() -> None:
    names = {'DID': _DID, 'load_private_jwk': load_private_jwk, 'SQLiteLabelStore': SQLiteLabelStore}
    guide = _run_example("subscriptions='skip'", json=json, os=importlib.import_module('os'), **names)
    label = guide['labeler'].create(_POST, 'spam')

    server: XrpcServer[None] = guide['server']
    response = test_client(server).com.atproto.label.query_labels({'uri_patterns': [_POST]})
    assert response.labels == [label]


@pytest.mark.asyncio
async def test_event_log() -> None:
    guide = _run_example('THREE_DAYS =')
    assert await guide['announce']('did:plc:bob') == 1

    server: AsyncXrpcServer[None] = guide['server']
    messages = subscribe(server, models.ComAtprotoSyncSubscribeRepos, {'cursor': 0})
    message = await messages.__anext__()
    await messages.aclose()
    assert isinstance(message, models.ComAtprotoSyncSubscribeRepos.Identity)
    assert (message.seq, message.did) == (1, 'did:plc:bob')
