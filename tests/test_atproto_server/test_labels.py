import asyncio
import typing as t
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from atproto_client import models
from atproto_client.exceptions import BadRequestError, RequestErrorBase, UnauthorizedError
from atproto_client.models.common import XrpcError
from atproto_client.models.utils import get_model_as_json
from atproto_server import AsyncXrpcServer, Context, XrpcServer, labels
from atproto_server.auth import ServiceCredentials
from atproto_server.exceptions import InvalidRequestError
from atproto_server.labels import (
    AsyncLabeler,
    Labeler,
    LabelStore,
    MemoryLabelStore,
    SQLiteLabelStore,
    StoredLabel,
    verify_label,
)
from atproto_subscription.exceptions import SubscriptionError
from atproto_testing import Identities, subscribe, test_client
from cryptography.hazmat.primitives.asymmetric.ec import SECP256K1, generate_private_key

from tests.test_atproto_server.helpers import call, failing, make_request, read_json

Label = models.ComAtprotoLabelDefs.Label
Report = models.ComAtprotoModerationCreateReport.Data

_DID = 'did:web:labeler.example.com'
_KEY = generate_private_key(SECP256K1())
_POST = 'at://did:plc:alice/app.bsky.feed.post/1'
_OTHER_POST = 'at://did:plc:alice/app.bsky.feed.post/2'
_ACCOUNT = 'did:plc:alice'
_CID = 'bafyreidimyfc6njtlzvuesnhzalaj7z6lfz5sysbgb6btlehycuwswp2ha'
_OTHER_CID = 'bafyreidfayvfuwqa7qlnopdjiqrxzs6blmoeu4rujcjtnci5beludirz2a'

_QUERY_NSID = 'com.atproto.label.queryLabels'
_SUBSCRIBE_NSID = 'com.atproto.label.subscribeLabels'
_REPORT_NSID = 'com.atproto.moderation.createReport'


@pytest.fixture(params=['memory', 'sqlite'])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> LabelStore:
    return MemoryLabelStore() if request.param == 'memory' else SQLiteLabelStore(tmp_path / 'labels.db')


@pytest.fixture
def labeler(store: LabelStore) -> Labeler:
    return Labeler(_DID, _KEY, store)


@pytest.fixture
def identities() -> Identities:
    return Identities()


def _serve(labeler: Labeler) -> 'XrpcServer[None]':
    server = XrpcServer()
    server.include(labeler)
    return server


def _query(
    labeler: Labeler, patterns: t.Sequence[str] = ('*',), **params: t.Any
) -> models.ComAtprotoLabelQueryLabels.Response:
    ctx: Context[None] = Context(models.ComAtprotoLabelQueryLabels.Main, make_request(_QUERY_NSID), None)
    values = {'uriPatterns': list(patterns), **params}
    return labeler._query(models.ComAtprotoLabelQueryLabels.ServerParams.model_validate(values), ctx)


def _get_values(response: models.ComAtprotoLabelQueryLabels.Response) -> t.List[str]:
    return [label.val for label in response.labels]


def test_store_replaces_a_label(store: LabelStore) -> None:
    assert store.get_last() == 0
    assert store.save('a', '', 'spam', b'1') == 1
    assert store.save('a', 'cid', 'spam', b'2') == 2
    assert store.save('a', '', 'rude', b'3') == 3
    assert store.save('a', '', 'spam', b'4') == 4

    assert store.get_last() == 4
    assert list(store.query(['a'], [], 0, 10)) == [StoredLabel(2, b'2'), StoredLabel(3, b'3'), StoredLabel(4, b'4')]


@pytest.mark.parametrize('threshold', [0, 5_000])
def test_store_query(store: LabelStore, monkeypatch: pytest.MonkeyPatch, threshold: int) -> None:
    monkeypatch.setattr(labels, '_BROAD_PREFIX_MATCHES', threshold)
    uris = ['at://a/1', 'at://a/2', 'at://ab/1', 'at://b/1', 'did:plc:a', 'at://a_/1', 'at://A/1']
    for uri in uris:
        store.save(uri, '', 'spam', uri.encode())

    def query(exact: t.Sequence[str], prefixes: t.Sequence[str], after: int = 0, limit: int = 10) -> t.List[str]:
        return [label.payload.decode() for label in store.query(exact, prefixes, after, limit)]

    assert query([], ['']) == uris
    assert query([], []) == []
    assert query(['at://b/1', 'at://a/1'], []) == ['at://a/1', 'at://b/1']
    assert query([], ['at://a/']) == ['at://a/1', 'at://a/2']
    assert query([], ['at://a_']) == ['at://a_/1']
    assert query(['did:plc:a'], ['at://a/', 'at://b', 'at://a/1']) == ['at://a/1', 'at://a/2', 'at://b/1', 'did:plc:a']
    assert query([], ['at://'], after=2, limit=2) == ['at://ab/1', 'at://b/1']


def test_sqlite_store_survives_a_restart(tmp_path: Path) -> None:
    first = SQLiteLabelStore(tmp_path / 'labels.db')
    first.save('a', '', 'spam', b'1')
    first.close()

    second = SQLiteLabelStore(tmp_path / 'labels.db')
    assert second.get_last() == 1
    assert second.save('a', '', 'spam', b'2') == 2


def test_create(labeler: Labeler) -> None:
    label = labeler.create(_POST, 'spam', cid=_CID)

    assert (label.src, label.uri, label.cid, label.val) == (_DID, _POST, _CID, 'spam')
    assert label.neg is None
    assert label.exp is None
    assert verify_label(label, labeler.did_key)
    assert _query(labeler).labels == [label]


def test_expiry(labeler: Labeler) -> None:
    expires_at = datetime(2030, 1, 1, 3, tzinfo=timezone(timedelta(hours=3)))
    label = labeler.create(_POST, 'spam', expires_at=expires_at)

    assert label.exp == '2030-01-01T00:00:00.000Z'
    assert verify_label(label, labeler.did_key)


@pytest.mark.parametrize(
    ('uri', 'val', 'options'),
    [
        ('not a uri', 'spam', {}),
        (_POST, '', {}),
        (_POST, 'x' * 129, {}),
        (_POST, 'spam', {'cid': 'cid'}),
        (_POST, 'spam', {'expires_at': datetime.now(timezone.utc).replace(tzinfo=None)}),
    ],
)
def test_malformed_label_is_refused(labeler: Labeler, uri: str, val: str, options: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValueError):
        labeler.create(uri, val, **options)
    assert _query(labeler).labels == []


def test_negate_replaces_the_label(labeler: Labeler) -> None:
    labeler.create(_ACCOUNT, 'spam')
    (negation,) = labeler.negate(_ACCOUNT, 'spam')

    assert negation.neg is True
    assert verify_label(negation, labeler.did_key)
    assert _query(labeler).labels == [negation]


def test_negate_covers_every_active_version(labeler: Labeler) -> None:
    labeler.create(_POST, 'spam', cid=_CID)
    labeler.create(_POST, 'spam')
    labeler.create(_POST, 'rude', cid=_CID)
    labeler.create(_OTHER_POST, 'spam')
    labeler.create(_POST, 'spam', cid=_OTHER_CID, expires_at=datetime.now(timezone.utc) - timedelta(days=1))

    assert [label.cid for label in labeler.negate(_POST, 'spam')] == [_CID, None]
    assert [(label.uri, label.val) for label in _query(labeler).labels if label.neg] == [(_POST, 'spam')] * 2


def test_negate_one_version(labeler: Labeler) -> None:
    labeler.create(_POST, 'spam', cid=_CID)
    labeler.create(_POST, 'spam', cid=_OTHER_CID)

    assert [label.cid for label in labeler.negate(_POST, 'spam', cid=_CID)] == [_CID]


def test_negate_an_unknown_label(labeler: Labeler) -> None:
    (negation,) = labeler.negate(_POST, 'spam')
    assert (negation.cid, negation.neg) == (None, True)


def test_negate_looks_at_every_page(labeler: Labeler, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(labels, '_PAGE_LENGTH', 2)
    for value in ('a', 'b', 'c', 'd'):
        labeler.create(_POST, value, cid=_CID)

    assert [label.cid for label in labeler.negate(_POST, 'd')] == [_CID]


def test_new_key_signs_stored_labels(store: LabelStore) -> None:
    Labeler(_DID, _KEY, store).create(_POST, 'spam')
    rotated = Labeler(_DID, generate_private_key(SECP256K1()), store)

    (label,) = _query(rotated).labels
    assert verify_label(label, rotated.did_key)


def test_query_pages(labeler: Labeler) -> None:
    for value in ('a', 'b', 'c'):
        labeler.create(_POST, value)

    first = _query(labeler, limit=2)
    assert _get_values(first) == ['a', 'b']
    second = _query(labeler, limit=2, cursor=first.cursor)
    assert _get_values(second) == ['c']
    last = _query(labeler, limit=2, cursor=second.cursor)
    assert (last.labels, last.cursor) == ([], None)


def test_query_patterns(labeler: Labeler) -> None:
    labeler.create(_POST, 'post')
    labeler.create(_OTHER_POST, 'other')
    labeler.create(_ACCOUNT, 'account')

    assert _get_values(_query(labeler, [_POST])) == ['post']
    assert _get_values(_query(labeler, ['at://did:plc:alice/*'])) == ['post', 'other']
    assert _get_values(_query(labeler, [_ACCOUNT, _OTHER_POST])) == ['other', 'account']
    assert _get_values(_query(labeler, [_POST, '*'])) == ['post', 'other', 'account']


def test_query_sources(labeler: Labeler) -> None:
    labeler.create(_POST, 'spam')

    assert _get_values(_query(labeler, sources=['did:plc:other', _DID])) == ['spam']
    assert _get_values(_query(labeler, sources=['did:plc:other'])) == []


@pytest.mark.parametrize(
    ('patterns', 'params'),
    [
        (['at://*/post'], {}),
        (['**'], {}),
        (['*'], {'cursor': 'x'}),
        (['*'], {'cursor': '-1'}),
        (['*'], {'cursor': ''}),
        (['*'], {'cursor': '9' * 30}),
        (['*'], {'cursor': '\u0661'}),
        ([f'at://{number}*' for number in range(51)], {}),
        ([f'at://{number}' for number in range(501)], {}),
    ],
)
def test_query_refuses(labeler: Labeler, patterns: t.List[str], params: t.Dict[str, str]) -> None:
    with pytest.raises(InvalidRequestError):
        _query(labeler, patterns, **params)


def test_query_takes_as_many_patterns_as_it_allows(labeler: Labeler) -> None:
    labeler.create(_POST, 'spam')
    patterns = [_POST, *(f'at://{number}' for number in range(499)), *(f'x{number}*' for number in range(50))]

    assert _get_values(_query(labeler, patterns)) == ['spam']


def test_query_over_http(labeler: Labeler) -> None:
    label = labeler.create(_POST, 'spam')
    client = test_client(_serve(labeler))

    response = client.com.atproto.label.query_labels({'uri_patterns': ['*']})
    assert response.labels == [label]
    assert verify_label(response.labels[0], labeler.did_key)


def test_subscribe(labeler: Labeler, store: LabelStore) -> None:
    labeler.create(_POST, 'old')
    labeler.create(_POST, 'spam')
    labeler.negate(_POST, 'old')

    # a labeler that has not created the labels itself takes them from the store
    server = _serve(Labeler(_DID, _KEY, store))
    messages = subscribe(server, models.ComAtprotoLabelSubscribeLabels, {'cursor': 0})
    received = [t.cast('models.ComAtprotoLabelSubscribeLabels.Labels', next(messages)) for _ in range(2)]
    messages.close()

    assert [(message.seq, message.labels[0].val) for message in received] == [(2, 'spam'), (3, 'old')]
    assert all(verify_label(message.labels[0], labeler.did_key) for message in received)


def _subscribe_from_the_start(labeler: t.Any) -> t.Any:
    ctx: Context[None] = Context(models.ComAtprotoLabelSubscribeLabels.Main, make_request(_SUBSCRIBE_NSID), None)
    return labeler._subscribe(models.ComAtprotoLabelSubscribeLabels.ServerParams(cursor=0), ctx)


def test_own_labels_arrive_without_a_poll(store: LabelStore, monkeypatch: pytest.MonkeyPatch) -> None:
    labeler = Labeler(_DID, _KEY, store)
    labeler.create(_POST, 'first')
    messages = _subscribe_from_the_start(labeler)
    next(messages)

    monkeypatch.setattr(store, 'get_last', failing(AssertionError('The reader polls')))
    created = labeler.create(_POST, 'spam')
    assert next(messages).labels == [created]
    assert labeler.negate(_POST, 'spam') == next(messages).labels


@pytest.mark.asyncio
async def test_own_labels_arrive_without_a_poll_in_an_event_loop(
    store: LabelStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    labeler = AsyncLabeler(_DID, _KEY, store)
    await labeler.create(_POST, 'first')
    messages = _subscribe_from_the_start(labeler)
    await messages.__anext__()

    monkeypatch.setattr(store, 'get_last', failing(AssertionError('The reader polls')))
    created = await labeler.create(_POST, 'spam')
    assert (await messages.__anext__()).labels == [created]
    assert await labeler.negate(_POST, 'spam') == (await messages.__anext__()).labels
    await messages.aclose()


def test_subscribe_with_a_cursor_in_the_future(labeler: Labeler) -> None:
    with pytest.raises(SubscriptionError) as error:
        next(subscribe(_serve(labeler), models.ComAtprotoLabelSubscribeLabels, {'cursor': 2**60}))

    assert isinstance(error.value.args[0], XrpcError)
    assert error.value.args[0].error == 'FutureCursor'


def test_did_document(labeler: Labeler) -> None:
    document = _serve(labeler).handle_http_route('/.well-known/did.json', make_request('', method='GET'))

    body = read_json(document)
    assert body['id'] == _DID
    assert body['verificationMethod'][0]['id'] == f'{_DID}#atproto_label'
    assert labeler.did_key.endswith(body['verificationMethod'][0]['publicKeyMultibase'])
    assert body['service'] == [
        {'id': '#atproto_labeler', 'type': 'AtprotoLabeler', 'serviceEndpoint': 'https://labeler.example.com'}
    ]


@pytest.mark.parametrize('kind', [Labeler, AsyncLabeler])
def test_no_did_document(kind: t.Callable[..., t.Union[Labeler, AsyncLabeler]]) -> None:
    assert not kind('did:plc:labeler', _KEY, MemoryLabelStore()).http_routes
    assert not kind(_DID, _KEY, MemoryLabelStore(), did_document=False).http_routes


def test_malformed_did() -> None:
    with pytest.raises(ValueError, match='is not a DID'):
        Labeler('labeler', _KEY, MemoryLabelStore())


def _create_report() -> Report:
    return Report(
        reason_type='com.atproto.moderation.defs#reasonSpam',
        subject=models.ComAtprotoAdminDefs.RepoRef(did=_ACCOUNT),
        reason='ads',
    )


def test_report(labeler: Labeler, identities: Identities) -> None:
    reports: t.List[t.Tuple[Report, str]] = []

    @labeler.create_report
    def handle(data: Report, ctx: Context[ServiceCredentials]) -> int:
        reports.append((data, ctx.auth.did))
        return len(reports)

    bob = identities.create('bob.test')
    response = test_client(_serve(labeler), as_=bob).com.atproto.moderation.create_report(_create_report())

    assert (response.id, response.reported_by, response.reason) == (1, bob.did, 'ads')
    assert response.reason_type == 'com.atproto.moderation.defs#reasonSpam'
    assert isinstance(response.subject, models.ComAtprotoAdminDefs.RepoRef)
    assert [reporter for _, reporter in reports] == [bob.did]


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize(
    ('audience', 'status'), [(_DID, 200), (f'{_DID}#atproto_labeler', 200), (f'{_DID}#atproto_pds', 401)]
)
def test_audience_of_a_report(identities: Identities, is_async: bool, audience: str, status: int) -> None:
    labeler_class, server_class = (AsyncLabeler, AsyncXrpcServer) if is_async else (Labeler, XrpcServer)
    resolver: t.Any = identities.async_resolver if is_async else identities.resolver
    labeler: t.Any = labeler_class(_DID, _KEY, MemoryLabelStore(), resolver=resolver)

    def handle(data: Report, ctx: Context[ServiceCredentials]) -> int:
        return 1

    labeler.create_report(handle)
    server: t.Any = server_class()
    server.include(labeler)
    token = identities.create('bob.test').create_service_token(audience, _REPORT_NSID)
    headers = {'authorization': f'Bearer {token}', 'content-type': 'application/json'}
    body = get_model_as_json(_create_report()).encode()
    assert call(server, _REPORT_NSID, method='POST', headers=headers, body=body).status == status


def test_refused_report(labeler: Labeler, identities: Identities) -> None:
    @labeler.create_report
    def handle(data: Report, ctx: Context[ServiceCredentials]) -> int:
        raise InvalidRequestError('Not ours')

    client = test_client(_serve(labeler), as_=identities.create('bob.test'))
    with pytest.raises(BadRequestError, match='Not ours'):
        client.com.atproto.moderation.create_report(_create_report())


def test_report_needs_a_token(labeler: Labeler) -> None:
    @labeler.create_report
    def handle(data: Report, ctx: Context[ServiceCredentials]) -> int:
        raise AssertionError

    with pytest.raises(UnauthorizedError):
        test_client(_serve(labeler)).com.atproto.moderation.create_report(_create_report())


def test_labeler_without_reports(labeler: Labeler, identities: Identities) -> None:
    client = test_client(_serve(labeler), as_=identities.create('bob.test'))
    with pytest.raises(RequestErrorBase) as error:
        client.com.atproto.moderation.create_report(_create_report())

    assert error.value.response is not None
    assert error.value.response.status_code == 501


def test_report_handler_is_checked(labeler: Labeler) -> None:
    async def handle(data: Report, ctx: Context[ServiceCredentials]) -> int:
        return 1

    with pytest.raises(TypeError, match='needs AsyncLabeler'):
        labeler.create_report(t.cast('t.Any', handle))
    with pytest.raises(TypeError):
        labeler.create_report(t.cast('t.Any', lambda: 1))


class _AsyncStore:
    """Store that a user could write."""

    def __init__(self) -> None:
        self._store = MemoryLabelStore()

    async def save(self, uri: str, cid: str, val: str, payload: bytes) -> int:
        await asyncio.sleep(0)
        return self._store.save(uri, cid, val, payload)

    async def query(
        self, uris: t.Sequence[str], prefixes: t.Sequence[str], after: int, limit: int
    ) -> t.Sequence[StoredLabel]:
        await asyncio.sleep(0)
        return self._store.query(uris, prefixes, after, limit)

    async def get_last(self) -> int:
        await asyncio.sleep(0)
        return self._store.get_last()


def test_synchronous_labeler_refuses_an_asynchronous_store() -> None:
    with pytest.raises(TypeError, match='AsyncLabeler'):
        Labeler(_DID, _KEY, t.cast('t.Any', _AsyncStore()))


@pytest.mark.parametrize('kind', ['memory', 'sqlite', 'asynchronous'])
@pytest.mark.parametrize('is_handler_async', [True, False])
@pytest.mark.asyncio
async def test_asynchronous_labeler(tmp_path: Path, identities: Identities, kind: str, is_handler_async: bool) -> None:
    stores = {'memory': MemoryLabelStore, 'asynchronous': _AsyncStore}
    store = SQLiteLabelStore(tmp_path / 'labels.db') if kind == 'sqlite' else stores[kind]()
    labeler = AsyncLabeler(_DID, _KEY, store)

    async def handle(data: Report, ctx: Context[ServiceCredentials]) -> int:
        await labeler.create(_ACCOUNT, 'reported')
        return 7

    def handle_blocking(data: Report, ctx: Context[ServiceCredentials]) -> int:
        return 7

    labeler.create_report(handle if is_handler_async else handle_blocking)
    server: AsyncXrpcServer[None] = AsyncXrpcServer()
    server.include(labeler)

    label = await labeler.create(_POST, 'spam', cid=_CID)
    client = test_client(server, as_=identities.create('bob.test'))
    assert (await client.com.atproto.label.query_labels({'uri_patterns': [_POST]})).labels == [label]
    assert (await client.com.atproto.moderation.create_report(_create_report())).id == 7

    messages = subscribe(server, models.ComAtprotoLabelSubscribeLabels, {'cursor': 0})
    message = await messages.__anext__()
    assert isinstance(message, models.ComAtprotoLabelSubscribeLabels.Labels)
    assert (message.seq, message.labels) == (1, [label])

    (negation,) = await labeler.negate(_POST, 'spam')
    assert negation.cid == _CID
    await messages.aclose()
