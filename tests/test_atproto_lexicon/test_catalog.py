import asyncio
import contextlib
import inspect
import json
import subprocess
import sys
import threading
import time
import typing as t
from pathlib import Path

import dns.exception
import dns.resolver
import httpx
import pytest
import typing_extensions as te
from atproto_core._guarded_transport import get_time_left
from atproto_core.cid import CID
from atproto_lexicon.catalog import AsyncLexiconCatalog, LexiconCatalog, _ExpiringCache
from atproto_lexicon.exceptions import (
    LexiconNotFoundError,
    LexiconNotPublishedError,
    LexiconResolutionError,
    LexiconValidationError,
)
from atproto_lexicon.stores import (
    AsyncLexiconStore,
    LexiconStore,
    MemoryLexiconStore,
    ResolvedLexicon,
    SQLiteLexiconStore,
)
from atproto_lexicon.validator import LexiconValidator

from tests.test_atproto_lexicon.fake_network import (
    COLLECTION,
    DID,
    FakeNetwork,
    Json,
    install,
    new_key,
    object_lexicon,
    record_lexicon,
)

_NOTE = 'com.example.note'
_TEXT = {'text': {'type': 'string', 'maxLength': 5}}
_CID = 'bafyreiclp443lavogvhj3d2ob2cxbfuscni2k5jk7bebjzg7khl3esabwq'


def _note(**fields: t.Any) -> Json:
    return {'$type': _NOTE, **fields}


def _ref(nsid: str) -> Json:
    return {'child': {'type': 'ref', 'ref': nsid}}


def _stored(document: Json, fetched_at: float) -> ResolvedLexicon:
    nsid = document['id']
    return ResolvedLexicon(nsid, f'at://{DID}/{COLLECTION}/{nsid}', _CID, document, fetched_at)


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> FakeNetwork:
    network = FakeNetwork()
    install(network, monkeypatch)
    return network


class _Catalog:
    """Drives either catalog from synchronous tests."""

    def __init__(self, loop: t.Optional[asyncio.AbstractEventLoop], **options: t.Any) -> None:
        self._loop = loop
        self._catalog = LexiconCatalog(**options) if loop is None else AsyncLexiconCatalog(**options)

    def validate(self, record: object, **options: t.Any) -> str:
        status: str = self._run(self._catalog.validate_record(record, **options))
        return status

    def resolve(self, nsid: str) -> t.List[ResolvedLexicon]:
        lexicons: t.List[ResolvedLexicon] = self._run(self._catalog.resolve(nsid))
        return lexicons

    def resolve_one(self, nsid: str) -> ResolvedLexicon:
        lexicon: ResolvedLexicon = self._run(self._catalog.resolve_one(nsid))
        return lexicon

    @property
    def cached_validators(self) -> t.Sized:
        return self._catalog._bundles

    def close_before_refresh(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Close the catalog between the decision to refresh a lexicon and the start of the refresh."""
        catalog = self._catalog
        start_refresh = catalog._start_refresh

        async def close_and_start_async(nsid: str) -> None:
            await t.cast('AsyncLexiconCatalog', catalog).close()
            start_refresh(nsid)

        def close_and_start_sync(nsid: str) -> None:
            t.cast('LexiconCatalog', catalog).close()
            start_refresh(nsid)

        is_sync = isinstance(catalog, LexiconCatalog)
        monkeypatch.setattr(catalog, '_start_refresh', close_and_start_sync if is_sync else close_and_start_async)

    def wait_until(self, condition: t.Callable[[], bool]) -> None:
        deadline = time.monotonic() + 5
        while not condition():
            assert time.monotonic() < deadline
            self.pause()

    def pause(self) -> None:
        if self._loop is None:
            time.sleep(0.01)
        else:
            self._loop.run_until_complete(asyncio.sleep(0.01))

    def close(self) -> None:
        self._run(self._catalog.close())

    def _run(self, result: t.Any) -> t.Any:
        return result if self._loop is None else self._loop.run_until_complete(result)


_NewCatalog = t.Callable[..., _Catalog]


@pytest.fixture(params=['sync', 'async'])
def new_catalog(request: pytest.FixtureRequest, network: FakeNetwork) -> t.Iterator[_NewCatalog]:
    loop = None if request.param == 'sync' else asyncio.new_event_loop()
    catalogs: t.List[_Catalog] = []

    def new(**options: t.Any) -> _Catalog:
        catalogs.append(_Catalog(loop, **options))
        return catalogs[-1]

    yield new

    for catalog in catalogs:
        catalog.close()
    if loop is not None:
        loop.close()


def test_record_is_checked_against_published_lexicon(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    catalog = new_catalog()

    assert catalog.validate(_note(text='hi')) == 'valid'
    assert catalog.validate(_note(text='hi'), validate=True, rkey='self') == 'valid'
    with pytest.raises(LexiconValidationError, match=r'^record/text: '):
        catalog.validate(_note(text='too long'))
    with pytest.raises(LexiconValidationError, match=r'^rkey: '):
        catalog.validate(_note(text='hi'), rkey='a/b')

    assert network.dns_names == ['_lexicon.example.com']
    assert network.fetched == [_NOTE]


def test_unavailable_lexicon(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    catalog = new_catalog()

    assert catalog.validate(_note()) == 'unknown'
    with pytest.raises(LexiconResolutionError, match=_NOTE):
        catalog.validate(_note(), validate=True)

    assert network.dns_names == ['_lexicon.example.com']


def test_check_can_be_skipped(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))

    assert new_catalog().validate(_note(text='too long'), validate=False) == 'unknown'
    assert network.dns_names == []


@pytest.mark.parametrize('record', [None, [], {}, {'$type': 1}, {'$type': 'note'}, {'$type': f'{_NOTE}#main'}])
@pytest.mark.parametrize('validate', [True, None])
def test_record_without_usable_type(
    network: FakeNetwork, new_catalog: _NewCatalog, record: object, validate: t.Optional[bool]
) -> None:
    with pytest.raises(LexiconValidationError):
        new_catalog().validate(record, validate=validate)

    assert network.dns_names == []


def test_type_that_is_not_a_record(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(object_lexicon(_NOTE))

    with pytest.raises(LexiconValidationError, match=r'^record/\$type: '):
        new_catalog().validate(_note())


def test_references_are_followed(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(
        record_lexicon(_NOTE, _ref('org.another.a')),
        object_lexicon('org.another.a', _ref('org.another.b')),
        object_lexicon('org.another.b', {**_TEXT, **_ref('org.another.a')}),
    )
    catalog = new_catalog(allow=['com.example.*'])

    assert catalog.validate(_note(child={'child': {'text': 'hi'}})) == 'valid'
    with pytest.raises(LexiconValidationError, match=r'^record/child/child/text: '):
        catalog.validate(_note(child={'child': {'text': 'too long'}}))

    assert [lexicon.nsid for lexicon in catalog.resolve(_NOTE)] == [_NOTE, 'org.another.a', 'org.another.b']
    assert network.fetched == [_NOTE, 'org.another.a', 'org.another.b']


def test_resolved_lexicon_names_its_origin(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    document = record_lexicon(_NOTE)
    network.publish(document)

    (lexicon,) = new_catalog().resolve(_NOTE)

    assert lexicon.uri == f'at://{DID}/{COLLECTION}/{_NOTE}'
    assert CID(lexicon.cid)
    assert lexicon.document == document


def test_missing_reference_makes_type_unknown(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _ref('org.another.a')))
    store = MemoryLexiconStore()

    assert new_catalog(store=store).validate(_note()) == 'unknown'
    assert store.get(_NOTE) is None


@pytest.mark.parametrize(
    ('options', 'error'), [({'max_depth': 2}, 'deeper than 2'), ({'max_lexicons': 3}, 'more than 3')]
)
def test_limits_of_references(
    network: FakeNetwork, new_catalog: _NewCatalog, options: t.Dict[str, int], error: str
) -> None:
    names = [_NOTE, 'com.example.a', 'com.example.b', 'com.example.c']
    for name, child in zip(names, names[1:]):
        network.publish(record_lexicon(name, _ref(child)) if name == _NOTE else object_lexicon(name, _ref(child)))
    network.publish(object_lexicon(names[-1]))

    with pytest.raises(LexiconResolutionError, match=error):
        new_catalog(**options).resolve(_NOTE)
    assert len(network.fetched) == 3

    exact = {'max_depth': 3, 'max_lexicons': 4}
    assert len(new_catalog(**exact).resolve(_NOTE)) == 4


def test_slow_resolution_is_given_up(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))

    with pytest.raises(LexiconResolutionError, match='too long'):
        new_catalog(timeout=-1).resolve(_NOTE)

    assert network.urls == []


@pytest.mark.parametrize(
    'txt',
    [
        [],
        [[b'v=spf1']],
        [[b'did=']],
        [[b'did=example.com']],
        [[b'did=\xff']],
        [[f'did={DID}'.encode()], [f'did={DID}'.encode()]],
    ],
)
def test_unusable_dns_record(network: FakeNetwork, new_catalog: _NewCatalog, txt: t.List[t.List[bytes]]) -> None:
    network.publish(record_lexicon(_NOTE))
    network.txt['_lexicon.example.com'] = txt

    assert new_catalog().validate(_note()) == 'unknown'
    assert network.urls == []


def test_dns_record_in_parts_among_others(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.txt['_lexicon.example.com'] = [[b'v=spf1'], [b'did=', DID.encode()]]

    assert new_catalog().validate(_note()) == 'valid'


def test_parent_domain_is_not_asked(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.put('com.example.sub.note', record_lexicon('com.example.sub.note'))

    assert new_catalog().validate({'$type': 'com.example.sub.note'}) == 'unknown'
    assert network.dns_names == ['_lexicon.sub.example.com']


@pytest.mark.parametrize(
    'document',
    [
        {'$type': COLLECTION, 'lexicon': 1, 'id': _NOTE},
        {**record_lexicon(_NOTE), '$type': 'com.example.other'},
        {**record_lexicon(_NOTE), 'lexicon': 2},
        {**record_lexicon(_NOTE), 'description': b'bytes'},
        {**record_lexicon(_NOTE), 'extra': CID(_CID)},
        record_lexicon('com.example.other'),
        record_lexicon(_NOTE, _ref('#missing')),
        record_lexicon(_NOTE, _ref('not an nsid')),
    ],
)
def test_unusable_document(network: FakeNetwork, new_catalog: _NewCatalog, document: Json) -> None:
    network.publish(record_lexicon(_NOTE))
    network.put(_NOTE, document)

    with pytest.raises(LexiconResolutionError):
        new_catalog().resolve(_NOTE)


def test_deeply_nested_document(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    definition: Json = {'type': 'string'}
    for _ in range(100):
        definition = {'type': 'array', 'items': definition}
    network.publish(record_lexicon(_NOTE, {'value': definition}))

    with pytest.raises(LexiconResolutionError):
        new_catalog().resolve(_NOTE)


def test_removed_lexicon_is_unknown(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.remove(_NOTE)

    with pytest.raises(LexiconResolutionError, match='no such lexicon'):
        new_catalog().resolve(_NOTE)


def test_resolve_one_ignores_references(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _ref('org.missing.thing')))
    catalog = new_catalog(allow=[_NOTE])

    lexicon = catalog.resolve_one(_NOTE)

    assert (lexicon.nsid, lexicon.document) == (_NOTE, record_lexicon(_NOTE, _ref('org.missing.thing')))
    assert catalog.resolve_one(_NOTE) == lexicon
    assert network.fetched == [_NOTE]
    with pytest.raises(LexiconNotFoundError, match='not allowed'):
        catalog.resolve_one('org.missing.thing')


def test_resolve_one_does_not_store(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _ref('#missing')))
    store = MemoryLexiconStore()

    assert new_catalog(store=store).resolve_one(_NOTE).nsid == _NOTE
    assert store.get(_NOTE) is None


def test_timeout_reaches_every_request(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    limits: t.List[float] = []
    network.before_fetch = lambda _: limits.append(get_time_left(1_000))

    new_catalog(timeout=2).resolve(_NOTE)
    new_catalog(timeout=2).resolve_one(_NOTE)

    assert len(limits) == len(network.dns_lifetimes) == 2
    assert all(limit is not None and 0 < limit <= 2 for limit in [*limits, *network.dns_lifetimes])


def test_lack_of_time_is_not_a_failure_of_the_last_lexicon(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    other = 'com.example.other'
    network.publish(record_lexicon(_NOTE, _ref(other)), record_lexicon(other))
    catalog = new_catalog(timeout=600)

    def use_up_the_time(nsid: str) -> None:
        network.elapsed += 601 if nsid == other else 0

    network.before_fetch = use_up_the_time

    with pytest.raises(LexiconResolutionError):
        catalog.resolve(_NOTE)

    network.before_fetch = lambda _: None
    assert catalog.resolve_one(other).nsid == other


def test_failure_to_compile_is_remembered(
    network: FakeNetwork, new_catalog: _NewCatalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    network.publish(record_lexicon(_NOTE, _ref('#missing')))
    compiled: t.List[object] = []

    def compile_lexicons(documents: t.Any, **options: t.Any) -> LexiconValidator:
        compiled.append(documents)
        return LexiconValidator(documents, **options)

    monkeypatch.setattr('atproto_lexicon.catalog.LexiconValidator', compile_lexicons)
    catalog = new_catalog(failure_ttl=60)

    for _ in range(3):
        with pytest.raises(LexiconResolutionError, match='Can not compile'):
            catalog.resolve(_NOTE)
    assert len(compiled) == 1

    network.clock_offset = 61
    with pytest.raises(LexiconResolutionError):
        catalog.resolve(_NOTE)
    assert len(compiled) == 2


def test_stale_lexicon_is_used_after_close(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    catalog = new_catalog(stale_ttl=10)
    assert catalog.validate(_note(text='a')) == 'valid'
    catalog.close()

    network.clock_offset = 11
    assert catalog.validate(_note(text='a')) == 'valid'
    catalog.pause()
    assert network.fetched == [_NOTE]


def test_absence_differs_from_outage(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.txt['_lexicon.silent.org'] = [[b'v=spf1']]
    catalog = new_catalog()

    # the second answer comes from the cache
    for nsid in ('com.example.missing', 'org.unknown.thing', 'org.silent.thing') * 2:
        with pytest.raises(LexiconNotPublishedError):
            catalog.resolve_one(nsid)
        with pytest.raises(LexiconNotPublishedError):
            catalog.resolve(nsid)

    network.fail(httpx.Response(400))
    for _ in range(2):
        with pytest.raises(LexiconResolutionError) as error:
            catalog.resolve_one(_NOTE)
        assert not isinstance(error.value, LexiconNotPublishedError)


def test_record_of_another_repository_is_refused(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.key = new_key(2)

    with pytest.raises(LexiconResolutionError):
        new_catalog().resolve(_NOTE)


@pytest.mark.parametrize('car', [b'', b'\xff' * 100, b'<html>'])
def test_malformed_proof(network: FakeNetwork, new_catalog: _NewCatalog, car: bytes) -> None:
    network.publish(record_lexicon(_NOTE))
    network.car = car

    with pytest.raises(LexiconResolutionError):
        new_catalog().resolve(_NOTE)


def test_rotated_key_is_looked_up_again(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE), record_lexicon('com.example.second'))
    catalog = new_catalog()
    assert catalog.validate(_note()) == 'valid'

    network.key = new_key(2)
    network.repo = type(network.repo)(DID, network.key)
    network.records.clear()
    network.publish(record_lexicon('com.example.second'))

    assert catalog.validate({'$type': 'com.example.second'}) == 'valid'


@pytest.mark.parametrize(
    'pds', ['http://pds.example.com', 'https://localhost', 'https://10.0.0.5', 'https://169.254.169.254']
)
def test_pds_that_must_not_be_requested(network: FakeNetwork, new_catalog: _NewCatalog, pds: str) -> None:
    network.publish(record_lexicon(_NOTE))
    network.pds = pds

    assert new_catalog().validate(_note()) == 'unknown'
    assert network.fetched == []


@pytest.mark.parametrize(
    ('pds', 'option'), [('http://localhost:2583', 'allow_localhost'), ('https://10.0.0.5', 'allow_private_network')]
)
def test_private_pds_on_request(network: FakeNetwork, new_catalog: _NewCatalog, pds: str, option: str) -> None:
    network.publish(record_lexicon(_NOTE))
    network.pds = pds

    assert new_catalog(**{option: True}).validate(_note()) == 'valid'


@pytest.mark.parametrize(
    ('failure', 'requests'),
    [
        (httpx.ConnectError('down'), 2),
        (httpx.Response(503), 2),
        (httpx.Response(429), 2),
        (httpx.Response(400), 1),
        (httpx.Response(302, headers={'location': 'https://127.0.0.1/'}), 1),
    ],
)
def test_failing_pds(
    network: FakeNetwork, new_catalog: _NewCatalog, failure: t.Union[Exception, httpx.Response], requests: int
) -> None:
    network.publish(record_lexicon(_NOTE))
    network.fail(failure)
    catalog = new_catalog(failure_ttl=60)

    assert [catalog.validate(_note()) for _ in range(3)] == ['unknown'] * 3
    assert len(network.fetched) == requests

    network.fail(failure, times=0)
    network.clock_offset += 61
    assert catalog.validate(_note()) == 'valid'


def test_temporary_failure_is_retried(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.fail(httpx.Response(503), times=1)

    assert new_catalog().validate(_note()) == 'valid'


@pytest.mark.parametrize('error', [dns.exception.Timeout, dns.resolver.NoNameservers, dns.resolver.NoAnswer])
def test_failing_dns(
    network: FakeNetwork, new_catalog: _NewCatalog, monkeypatch: pytest.MonkeyPatch, error: t.Type[Exception]
) -> None:
    def fail(*_: t.Any, **__: t.Any) -> None:
        raise error

    monkeypatch.setattr(dns.resolver, 'resolve', fail)
    monkeypatch.setattr('dns.asyncresolver.resolve', fail)

    assert new_catalog().validate(_note()) == 'unknown'


def test_stale_lexicon_is_used_while_it_is_refreshed(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    catalog = new_catalog(stale_ttl=100, max_ttl=1_000)
    assert catalog.validate(_note(text='hi')) == 'valid'

    network.put(_NOTE, record_lexicon(_NOTE, {'text': {'type': 'integer'}}))
    network.clock_offset += 101
    assert catalog.validate(_note(text='hi')) == 'valid'

    def is_refreshed() -> bool:
        try:
            return catalog.validate(_note(text=1)) == 'valid'
        except LexiconValidationError:
            return False

    catalog.wait_until(is_refreshed)
    assert network.fetched == [_NOTE] * 2


def test_unreachable_authority_does_not_stop_validation(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    catalog = new_catalog(stale_ttl=100, max_ttl=1_000, failure_ttl=50)
    assert catalog.validate(_note(text='hi')) == 'valid'

    network.fail(httpx.Response(400))
    network.clock_offset += 101
    assert catalog.validate(_note(text='hi')) == 'valid'
    catalog.wait_until(lambda: len(network.fetched) == 2)
    for _ in range(5):
        assert catalog.validate(_note(text='hi')) == 'valid'
        catalog.pause()
    assert len(network.fetched) == 2

    network.clock_offset += 51
    assert catalog.validate(_note(text='hi')) == 'valid'
    catalog.wait_until(lambda: len(network.fetched) == 3)

    network.clock_offset += 1_000
    assert catalog.validate(_note(text='hi')) == 'unknown'


def test_broken_update_does_not_replace_working_lexicon(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    store = MemoryLexiconStore()
    catalog = new_catalog(store=store, stale_ttl=100, max_ttl=1_000)
    assert catalog.validate(_note(text='hi')) == 'valid'
    before = store.get(_NOTE)

    network.put(_NOTE, record_lexicon(_NOTE, _ref('org.another.missing')))
    network.clock_offset += 101
    assert catalog.validate(_note(text='hi')) == 'valid'
    catalog.wait_until(lambda: '_lexicon.another.org' in network.dns_names)
    catalog.pause()

    assert catalog.validate(_note(text='hi')) == 'valid'
    assert store.get(_NOTE) == before


class _CountingStore(MemoryLexiconStore):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    @te.override
    def get(self, nsid: str) -> t.Optional[ResolvedLexicon]:
        self.reads += 1
        return super().get(nsid)


def test_one_refresh_runs_at_a_time(network: FakeNetwork, monkeypatch: pytest.MonkeyPatch) -> None:
    network.publish(record_lexicon(_NOTE))
    store = _CountingStore()
    catalog = LexiconCatalog(store=store, stale_ttl=100, max_ttl=1_000)
    assert catalog.validate_record(_note()) == 'valid'

    can_answer = threading.Event()

    def answer_late(*_: t.Any, **__: t.Any) -> t.List[t.Any]:
        can_answer.wait(5)
        return []

    monkeypatch.setattr(dns.resolver, 'resolve', answer_late)
    network.clock_offset += 101
    for _ in range(10):
        assert catalog.validate_record(_note()) == 'valid'
        time.sleep(0.01)

    can_answer.set()
    catalog.close()
    assert store.reads == 2


def test_refresh_keeps_a_reference_that_is_unreachable(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, _ref('org.another.a')), object_lexicon('org.another.a', _TEXT))
    catalog = new_catalog(stale_ttl=100, max_ttl=1_000)
    assert catalog.validate(_note()) == 'valid'

    network.put(_NOTE, record_lexicon(_NOTE, _ref('org.another.a'), required=['child']))
    del network.txt['_lexicon.another.org']
    network.clock_offset += 101
    assert catalog.validate(_note()) == 'valid'

    def is_refreshed() -> bool:
        try:
            catalog.validate(_note())
        except LexiconValidationError:
            return True
        return False

    catalog.wait_until(is_refreshed)
    assert catalog.validate(_note(child={'text': 'hi'})) == 'valid'


class _AsyncStore(AsyncLexiconStore):
    def __init__(self, store: LexiconStore) -> None:
        self._store = store

    @te.override
    async def get(self, nsid: str) -> t.Optional[ResolvedLexicon]:
        return self._store.get(nsid)

    @te.override
    async def set(self, lexicon: ResolvedLexicon) -> None:
        self._store.set(lexicon)


def test_store_outlives_catalog(network: FakeNetwork, new_catalog: _NewCatalog, tmp_path: Path) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    path = tmp_path / 'lexicons.db'
    first = new_catalog(store=SQLiteLexiconStore(path)).resolve(_NOTE)

    assert new_catalog(store=SQLiteLexiconStore(path)).resolve(_NOTE) == first
    assert network.fetched == [_NOTE]


@pytest.mark.asyncio
@pytest.mark.usefixtures('network')
async def test_asynchronous_store() -> None:
    store = MemoryLexiconStore()
    store.set(_stored(record_lexicon(_NOTE), time.time()))
    catalog = AsyncLexiconCatalog(store=_AsyncStore(store))

    assert await catalog.validate_record(_note()) == 'valid'
    await catalog.close()


def test_stale_lexicon_from_store_is_used_and_refreshed(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    store = MemoryLexiconStore()
    store.set(_stored(record_lexicon(_NOTE, _TEXT), time.time() - 200))
    catalog = new_catalog(store=store, stale_ttl=100, max_ttl=1_000)

    assert catalog.validate(_note(text='hi')) == 'valid'
    catalog.wait_until(lambda: network.fetched == [_NOTE])


def test_pinned_catalog_never_uses_the_network(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon('com.example.other'), record_lexicon('com.example.half', _ref('com.example.other')))
    store = MemoryLexiconStore()
    store.set(_stored(record_lexicon(_NOTE, _TEXT), fetched_at=0))
    store.set(_stored(record_lexicon('com.example.half', _ref('com.example.other')), fetched_at=0))
    catalog = new_catalog(store=store, pinned=True)

    assert catalog.validate(_note(text='hi')) == 'valid'
    assert catalog.validate({'$type': 'com.example.other'}) == 'unknown'
    assert catalog.validate({'$type': 'com.example.half'}) == 'unknown'
    with pytest.raises(LexiconNotFoundError):
        catalog.validate({'$type': 'com.example.other'}, validate=True)

    assert network.dns_names == network.urls == []


@pytest.mark.parametrize(
    ('allow', 'is_allowed'),
    [
        (['com.example.*'], True),
        (['com.*'], True),
        (['*'], True),
        ([_NOTE], True),
        (['org.another.*', _NOTE], True),
        ([], False),
        (['com.exam.*'], False),
        (['com.example.not'], False),
        (['com.example.note.*'], False),
    ],
)
def test_allowed_types(network: FakeNetwork, new_catalog: _NewCatalog, allow: t.List[str], is_allowed: bool) -> None:
    network.publish(record_lexicon(_NOTE))

    assert new_catalog(allow=allow).validate(_note()) == ('valid' if is_allowed else 'unknown')
    assert bool(network.dns_names) == is_allowed


@pytest.mark.parametrize('pattern', ['', 'com.example', 'com.exam*', '*.example', 'com.*.note', '.*', 'com.example.'])
def test_malformed_pattern(pattern: str) -> None:
    with pytest.raises(ValueError, match='Not an NSID'):
        LexiconCatalog(allow=[pattern])


def test_malformed_options() -> None:
    with pytest.raises(TypeError):
        LexiconCatalog(allow='com.example.*')
    with pytest.raises(ValueError, match='stale_ttl'):
        LexiconCatalog(stale_ttl=2, max_ttl=1)


def test_legacy_blobs_on_request(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE, {'image': {'type': 'blob'}}))
    record = _note(image={'cid': _CID, 'mimeType': 'image/png'})

    assert new_catalog(allow_legacy_blobs=True).validate(record) == 'valid'
    with pytest.raises(LexiconValidationError):
        new_catalog().validate(record)


def test_threads_resolve_a_lexicon_once(network: FakeNetwork) -> None:
    network.publish(record_lexicon(_NOTE))
    catalog = LexiconCatalog()
    barrier = threading.Barrier(8)
    results: t.List[str] = []

    def validate() -> None:
        barrier.wait()
        results.append(catalog.validate_record(_note()))

    threads = [threading.Thread(target=validate) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    catalog.close()

    assert results == ['valid'] * 8
    assert network.fetched == [_NOTE]


@pytest.mark.asyncio
async def test_tasks_resolve_a_lexicon_once(network: FakeNetwork) -> None:
    network.publish(record_lexicon(_NOTE))
    catalog = AsyncLexiconCatalog()

    results = await asyncio.gather(*(catalog.validate_record(_note()) for _ in range(8)))
    await catalog.close()

    assert results == ['valid'] * 8
    assert network.fetched == [_NOTE]


def test_sqlite_store(tmp_path: Path) -> None:
    store = SQLiteLexiconStore(tmp_path / 'lexicons.db')
    old = _stored(record_lexicon(_NOTE), 1.5)
    new = _stored(record_lexicon(_NOTE, {'text': {'type': 'string', 'default': '\u00e9'}}), 2.5)

    assert store.get(_NOTE) is None
    store.set(old)
    assert store.get(_NOTE) == old
    store.set(new)
    assert store.get(_NOTE) == new


def test_sqlite_store_refuses_memory() -> None:
    with pytest.raises(ValueError, match='MemoryLexiconStore'):
        SQLiteLexiconStore(':memory:')


@pytest.mark.parametrize('method', ['__init__', 'validate_record', 'resolve', 'close'])
def test_both_catalogs_take_the_same_arguments(method: str) -> None:
    sync_parameters = inspect.signature(getattr(LexiconCatalog, method)).parameters
    async_parameters = inspect.signature(getattr(AsyncLexiconCatalog, method)).parameters

    assert {name: p.default for name, p in sync_parameters.items()} == {
        name: p.default for name, p in async_parameters.items()
    }


@pytest.mark.parametrize('module', ['models', 'parser', 'refs', 'validator', 'stores'])
def test_light_modules_do_not_load_network_packages(module: str) -> None:
    code = f'import sys, atproto_lexicon.{module}\nprint(*sys.modules)'
    output = subprocess.run(  # noqa: S603
        [sys.executable, '-c', code], capture_output=True, text=True, check=True
    ).stdout

    assert not {'httpx', 'dns', 'cryptography', 'atproto_identity', 'atproto_repo'} & set(output.split())


def test_parsing_and_compilation_do_not_block_the_event_loop(
    network: FakeNetwork, monkeypatch: pytest.MonkeyPatch
) -> None:
    network.publish(record_lexicon(_NOTE))
    threads: t.Dict[str, t.Set[int]] = {}

    def record_threads(path: str) -> None:
        module, name = path.rsplit('.', 1)
        func = getattr(sys.modules[module], name)

        def record(*args: t.Any, **kwargs: t.Any) -> object:
            threads.setdefault(path, set()).add(threading.get_ident())
            result: object = func(*args, **kwargs)
            return result

        monkeypatch.setattr(path, record)

    paths = [
        'atproto_lexicon._resolution.verify_record_proof',
        'atproto_lexicon._resolution.parse_document',
        'atproto_lexicon.catalog.parse_document',
        'atproto_lexicon.catalog.LexiconValidator',
        'atproto_lexicon.catalog._get_size',
    ]
    for path in paths:
        record_threads(path)

    async def resolve() -> None:
        catalog = AsyncLexiconCatalog()
        await catalog.resolve(_NOTE)
        await catalog.close()

    asyncio.run(resolve())

    assert sorted(threads) == sorted(paths)
    assert threading.get_ident() not in set().union(*threads.values())


def test_lexicons_of_one_type_are_limited_in_size(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    other = 'com.example.other'
    large = {'text': {'type': 'string', 'description': 'a' * 600_000}}
    network.publish(record_lexicon(_NOTE, {**large, **_ref(other)}), record_lexicon(other, large))
    catalog = new_catalog()

    assert catalog.validate({'$type': other}) == 'valid'
    with pytest.raises(LexiconResolutionError, match='more than 1048576 bytes'):
        catalog.resolve(_NOTE)


def test_large_validators_are_not_kept(
    network: FakeNetwork, new_catalog: _NewCatalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    network.publish(record_lexicon(_NOTE))
    monkeypatch.setattr('atproto_lexicon.catalog._MAX_VALIDATORS_SIZE', 100)
    catalog = new_catalog()

    assert catalog.resolve(_NOTE) == catalog.resolve(_NOTE)
    assert len(catalog.cached_validators) == 0


@pytest.mark.parametrize('nsid', [_NOTE, 'com.example.missing'])
def test_large_attempts_are_not_kept(
    network: FakeNetwork, new_catalog: _NewCatalog, monkeypatch: pytest.MonkeyPatch, nsid: str
) -> None:
    network.publish(record_lexicon(_NOTE))
    monkeypatch.setattr('atproto_lexicon.catalog._MAX_ATTEMPTS_SIZE', 20)
    catalog = new_catalog()

    for _ in range(2):
        with contextlib.suppress(LexiconResolutionError):
            catalog.resolve_one(nsid)

    assert network.fetched == [nsid, nsid]


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> t.List[float]:
    now = [0.0]
    monkeypatch.setattr('atproto_lexicon.catalog.time.time', lambda: now[0])
    return now


@pytest.mark.usefixtures('clock')
def test_cache_drops_the_least_recently_used_entry() -> None:
    cache: _ExpiringCache[str] = _ExpiringCache(max_entries=2, max_size=100)
    cache.set('a', 'A', 1, 1)
    cache.set('b', 'B', 1, 1)
    assert cache.get('a') == 'A'
    cache.set('c', 'C', 1, 1)

    assert [cache.get(key) for key in 'abc'] == ['A', None, 'C']


@pytest.mark.usefixtures('clock')
def test_cache_is_limited_by_the_sum_of_the_sizes() -> None:
    cache: _ExpiringCache[str] = _ExpiringCache(max_entries=100, max_size=10)
    cache.set('a', 'A', 1, 6)
    cache.set('a', 'A', 1, 5)
    cache.set('b', 'B', 1, 5)
    assert [cache.get(key) for key in 'ab'] == ['A', 'B']

    cache.set('c', 'C', 1, 6)
    assert [cache.get(key) for key in 'abc'] == [None, None, 'C']

    cache.set('d', 'D', 1, 11)
    assert len(cache) == 0


def test_cache_drops_expired_entries(clock: t.List[float]) -> None:
    cache: _ExpiringCache[str] = _ExpiringCache(max_entries=100, max_size=10)
    cache.set('a', 'A', 9, 4)
    cache.set('b', 'B', 5, 4)

    clock[0] = 5
    cache.set('c', 'C', 9, 6)
    assert [cache.get(key) for key in 'abc'] == ['A', None, 'C']

    clock[0] = 9
    assert cache.get('a') is None
    assert len(cache) == 1


def _get_failure(catalog: _Catalog, nsid: str = _NOTE) -> str:
    with pytest.raises(LexiconResolutionError) as error:
        catalog.resolve(nsid)

    return str(error.value)


def test_invalid_lexicon_has_a_short_error(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    network.publish(record_lexicon(_NOTE))
    network.put(_NOTE, record_lexicon(_NOTE, {f'p{index}': 1 for index in range(2_000)}))
    catalog = new_catalog()

    message = _get_failure(catalog)

    assert len(message) < 2_100
    assert message.endswith('; and 1995 more')


def test_unresolved_references_have_a_short_error(network: FakeNetwork, new_catalog: _NewCatalog) -> None:
    long_name = 'a' * 10_000
    references = {f'p{index}': {'type': 'ref', 'ref': f'#{index}{long_name}'} for index in range(50)}
    network.publish(record_lexicon(_NOTE, references))

    message = _get_failure(new_catalog())

    assert len(message) < 2_100
    assert message.endswith(', and 45 more')


@pytest.mark.parametrize(
    'broken',
    [
        {'required': ['x\nforged \x1b[31m']},
        {'properties': {'x': {'type': 'ref', 'ref': '#x\nforged \x1b[31m'}}},
        {'properties': {'x': {'type': 'ref', 'ref': 'com.x\nforged \x1b[31m.y'}}},
    ],
)
def test_error_has_no_control_characters(network: FakeNetwork, new_catalog: _NewCatalog, broken: Json) -> None:
    network.publish(record_lexicon(_NOTE))
    network.put(_NOTE, record_lexicon(_NOTE, **broken))

    message = _get_failure(new_catalog())

    assert 'forged' in message
    assert message.isprintable()


def test_lexicon_missing_in_a_pinned_store_has_a_short_error(new_catalog: _NewCatalog) -> None:
    store = MemoryLexiconStore()
    store.set(_stored(record_lexicon(_NOTE, _ref('com.x\n' + 'a' * 10_000)), 0))

    with pytest.raises(LexiconNotFoundError) as error:
        new_catalog(store=store, pinned=True).resolve(_NOTE)

    assert len(str(error.value)) < 2_100
    assert str(error.value).isprintable()


def _get_stored_size(document: Json) -> int:
    lexicon = _stored(document, 5)
    return 400 + len(lexicon.nsid) + len(lexicon.uri) + len(lexicon.cid) + len(json.dumps(document))


def test_default_store_drops_the_least_recently_used_lexicon(
    network: FakeNetwork, new_catalog: _NewCatalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr('atproto_lexicon.catalog._MAX_VALIDATORS_SIZE', 0)
    monkeypatch.setattr('atproto_lexicon.catalog._MAX_ATTEMPTS_SIZE', 0)
    nsids = [f'com.example.n{index}' for index in range(3)]
    network.publish(*(record_lexicon(nsid) for nsid in nsids))
    monkeypatch.setattr('atproto_lexicon.catalog._MAX_STORE_SIZE', 2 * _get_stored_size(record_lexicon(nsids[0])))
    catalog = new_catalog()

    for nsid in [nsids[0], nsids[1], nsids[0], nsids[2], nsids[0]]:
        catalog.resolve(nsid)
    assert network.fetched == nsids

    catalog.resolve(nsids[1])
    assert network.fetched == [*nsids, nsids[1]]


def test_store_of_the_user_has_no_limit(
    network: FakeNetwork, new_catalog: _NewCatalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr('atproto_lexicon.catalog._MAX_STORE_SIZE', 0)
    network.publish(record_lexicon(_NOTE))
    store = MemoryLexiconStore()

    new_catalog(store=store).resolve(_NOTE)

    assert store.get(_NOTE) is not None


def test_size_of_a_memory_store() -> None:
    documents = [record_lexicon(f'com.example.n{index}') for index in range(3)]
    size = _get_stored_size(documents[0])
    store = MemoryLexiconStore(max_size=2 * size)

    for document in [documents[0], documents[0], documents[1]]:
        store.set(_stored(document, 5))
    assert [store.get(document['id']) for document in documents] == [
        _stored(documents[0], 5),
        _stored(documents[1], 5),
        None,
    ]

    store.set(_stored(record_lexicon(_NOTE, {'x' * 2 * size: {'type': 'boolean'}}), 5))
    assert store.get(_NOTE) is None


def test_size_of_a_memory_store_with_minimal_lexicons() -> None:
    documents: t.List[Json] = [{'lexicon': 1, 'id': f'com.example.n{index:04}', 'defs': {}} for index in range(1_000)]
    store = MemoryLexiconStore(max_size=100 * _get_stored_size(documents[0]))
    for document in documents:
        store.set(_stored(document, 5))

    kept = [document['id'] for document in documents if store.get(document['id']) is not None]

    assert kept == [document['id'] for document in documents[-100:]]


def test_close_while_a_stale_lexicon_is_used(
    network: FakeNetwork,
    new_catalog: _NewCatalog,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    network.publish(record_lexicon(_NOTE, _TEXT))
    catalog = new_catalog(stale_ttl=10)
    catalog.validate(_note(text='a'))
    network.clock_offset = 11
    catalog.close_before_refresh(monkeypatch)

    assert catalog.validate(_note(text='a')) == 'valid'

    catalog.pause()
    assert network.fetched == [_NOTE]
    # other tests may have turned on the logs of httpx
    assert [record for record in caplog.records if record.name != 'httpx'] == []
