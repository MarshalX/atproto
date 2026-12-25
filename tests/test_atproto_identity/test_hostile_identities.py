import asyncio
import json
import typing as t
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import typing_extensions as te
from atproto_core._safe_http import MAX_RESPONSE_SIZE
from atproto_core.did_doc import DidDocument
from atproto_core.exceptions import AtProtocolError
from atproto_identity.cache import in_memory_cache
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache
from atproto_identity.did.resolver import AsyncDidResolver, DidResolver
from atproto_identity.did.resolvers.base_resolver import _BaseResolver
from atproto_identity.did.resolvers.plc_resolver import DidPlcResolver
from atproto_identity.exceptions import (
    AtprotoDataParseError,
    DidNotFoundError,
    DidPlcResolverError,
    DidWebResolverError,
    PoorlyFormattedDidDocumentError,
    PoorlyFormattedDidError,
    UnsupportedDidWebPathError,
)
from atproto_identity.handle.resolver import AsyncHandleResolver, HandleResolver
from dns.rdataclass import IN
from dns.rdatatype import TXT as TXT_TYPE
from dns.rdtypes.ANY.TXT import TXT

_Client = httpx.Client
_AsyncClient = httpx.AsyncClient

_DID = 'did:web:example.com'
_DID_PLC = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'
_KEY = 'zQ3shc6V2kvUxn7hNmPy9JMToKT7u2NH27SnKNxGL1GcBcS4j'


class _Server:
    """Answers every request with the same response."""

    def __init__(self) -> None:
        self.urls: t.List[str] = []
        self.response = httpx.Response(200)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        return httpx.Response(self.response.status_code, headers=self.response.headers, content=self.response.content)

    def respond(self, content: t.Union[bytes, t.Dict[str, t.Any]]) -> None:
        self.response = httpx.Response(200, content=content if isinstance(content, bytes) else json.dumps(content))


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> _Server:
    server = _Server()

    transport = httpx.MockTransport(server.handle)

    def make_client(**kwargs: t.Any) -> httpx.Client:
        kwargs['transport'] = transport
        return _Client(**kwargs)

    def make_async_client(**kwargs: t.Any) -> httpx.AsyncClient:
        kwargs['transport'] = transport
        return _AsyncClient(**kwargs)

    monkeypatch.setattr(httpx, 'Client', make_client)
    monkeypatch.setattr(httpx, 'AsyncClient', make_async_client)

    return server


_CallResolver = t.Callable[..., t.Any]


@pytest.fixture(params=['sync', 'async'])
def call_did_resolver(request: pytest.FixtureRequest, server: _Server) -> _CallResolver:
    """Call a method of a new DID resolver, synchronous or asynchronous."""

    def call(method: str, did: str, **options: t.Any) -> t.Any:
        if request.param == 'sync':
            return getattr(DidResolver(**options), method)(did)

        return asyncio.run(getattr(AsyncDidResolver(**options), method)(did))

    return call


def _did_doc(key: str = _KEY, key_type: str = 'Multikey', **fields: t.Any) -> t.Dict[str, t.Any]:
    return {
        'id': _DID,
        'verificationMethod': [{'id': '#atproto', 'type': key_type, 'controller': _DID, 'publicKeyMultibase': key}],
        **fields,
    }


@pytest.mark.parametrize(
    'did',
    [
        '',
        'did',
        'did:web',
        'did:web:',
        'did:plc:',
        'did:web:evil.example#x',
        'did:web:evil.example?x',
        'did:web:evil.example/x',
        'did:web:evil.example\n',
        'did:web:evil example',
        'did:web:user@evil.example',
        'did:web:user%40evil.example',
        'did:web:evil.example%2Fx',
        'did:web:evil.example%23x',
        'did:web:evil.example%3A8443',
        'did:web:%3A3000',
        'did:web:[::1]',
        'did:web:%5B%3A%3A1%5D',
        'did:web:b\u00fccher.example',
        'did:web:\ud800',
        'did:web:.',
        'did:web:a..example',
        'did:web:evil.example.',
        f'did:web:{"a" * 64}.example',
        f'did:web:{"a." * 126}example',
        f'did:web:{"a" * 3000}',
        'did:web:localhost%3A3000',
        'did:web:localhost%3a3000',
        'did:web:127.0.0.1%3A3000',
        'did:plc:a/../b',
        'did:plc:a#b',
        'did:plc:a?b',
    ],
)
def test_did_with_invalid_syntax_is_rejected_before_request(
    call_did_resolver: _CallResolver, server: _Server, did: str
) -> None:
    with pytest.raises(PoorlyFormattedDidError):
        call_did_resolver('resolve', did)

    assert server.urls == []


def test_plc_resolver_used_directly_rejects_invalid_did(server: _Server) -> None:
    with pytest.raises(PoorlyFormattedDidError):
        DidPlcResolver('https://plc.directory').resolve('did:plc:a#b')

    assert server.urls == []


def test_did_web_with_path_is_rejected_before_request(call_did_resolver: _CallResolver, server: _Server) -> None:
    with pytest.raises(UnsupportedDidWebPathError):
        call_did_resolver('resolve', 'did:web:evil.example:user')

    assert server.urls == []


@pytest.mark.parametrize(
    'did',
    [
        'did:web:xn--a.example',
        'did:web:xn--.example',
        'did:web:999.1.1.1',
        'did:web:localhost',
        'did:web:intranet',
        'did:web:127.0.0.1',
        'did:web:2130706433',
        'did:web:0x7f.1',
        'did:web:10.0.0.5',
        'did:web:169.254.169.254',
        'did:web:metadata.google.internal',
        'did:web:db.internal',
        'did:web:printer.local',
    ],
)
def test_host_that_must_not_be_requested(call_did_resolver: _CallResolver, server: _Server, did: str) -> None:
    with pytest.raises(DidWebResolverError):
        call_did_resolver('resolve', did)

    assert server.urls == []


@pytest.mark.parametrize(
    ('did', 'options', 'url'),
    [
        (_DID, {}, 'https://example.com/.well-known/did.json'),
        ('did:web:localhost', {'allow_localhost': True}, 'http://localhost/.well-known/did.json'),
        ('did:web:localhost%3A3000', {'allow_localhost': True}, 'http://localhost:3000/.well-known/did.json'),
        ('did:web:localhost%3a3000', {'allow_localhost': True}, 'http://localhost:3000/.well-known/did.json'),
        (_DID, {'allow_localhost': True}, 'https://example.com/.well-known/did.json'),
        ('did:web:10.0.0.5', {'allow_private_network': True}, 'https://10.0.0.5/.well-known/did.json'),
        ('did:web:intranet', {'allow_private_network': True}, 'https://intranet/.well-known/did.json'),
        ('did:web:pds.internal', {'allow_private_network': True}, 'https://pds.internal/.well-known/did.json'),
    ],
)
def test_did_web_url(
    call_did_resolver: _CallResolver, server: _Server, did: str, options: t.Dict[str, t.Any], url: str
) -> None:
    server.respond({'id': did})

    assert call_did_resolver('resolve', did, **options).id == did
    assert server.urls == [url]


@pytest.mark.parametrize(
    ('did', 'options'),
    [
        ('did:web:localhost%3A3000', {'allow_private_network': True}),
        ('did:web:example.com%3A3000', {'allow_localhost': True, 'allow_private_network': True}),
        ('did:web:127.0.0.1%3A3000', {'allow_localhost': True}),
        ('did:web:localhost%3A3000%2Fx', {'allow_localhost': True}),
        ('did:web:localhost%3A', {'allow_localhost': True}),
    ],
)
def test_options_do_not_allow_other_ports(
    call_did_resolver: _CallResolver, server: _Server, did: str, options: t.Dict[str, t.Any]
) -> None:
    with pytest.raises(PoorlyFormattedDidError):
        call_did_resolver('resolve', did, **options)

    assert server.urls == []


def test_plc_directory_may_be_private(call_did_resolver: _CallResolver, server: _Server) -> None:
    server.respond({'id': _DID_PLC})

    assert call_did_resolver('resolve', _DID_PLC, plc_url='http://localhost:2582').id == _DID_PLC
    assert server.urls == [f'http://localhost:2582/{_DID_PLC}']


def test_oversized_document(call_did_resolver: _CallResolver, server: _Server) -> None:
    server.respond(b' ' * (MAX_RESPONSE_SIZE + 1))

    with pytest.raises(DidWebResolverError):
        call_did_resolver('resolve', _DID)


def test_redirect_is_not_followed(call_did_resolver: _CallResolver, server: _Server) -> None:
    server.response = httpx.Response(302, headers={'location': 'https://127.0.0.1/'})

    with pytest.raises(DidWebResolverError, match='302'):
        call_did_resolver('resolve', _DID)

    assert len(server.urls) == 1


@pytest.mark.parametrize('did', [_DID, _DID_PLC])
@pytest.mark.parametrize(
    'content',
    [
        b'',
        b'<html></html>',
        b'{"id": "\xff"}',
        b'{"id": "\\ud800"}',
        pytest.param(b'{"a":' * 10_000, id='deep'),
        pytest.param(b'{"id": ' + b'9' * 10_000 + b'}', id='large_number'),
        b'null',
        b'[]',
        b'{}',
        b'{"id": 1}',
        b'{"id": "did:web:another.example"}',
        b'{"id": "did:web:example.com", "service": {}}',
    ],
)
def test_malformed_document(call_did_resolver: _CallResolver, server: _Server, did: str, content: bytes) -> None:
    server.respond(content)

    with pytest.raises(PoorlyFormattedDidDocumentError):
        call_did_resolver('resolve', did)


@pytest.mark.parametrize(('did', 'error'), [(_DID, DidWebResolverError), (_DID_PLC, DidPlcResolverError)])
@pytest.mark.parametrize('location', [b'https://xn--a/', b'mailto:x', b'http://[', b'https://a:99999/', b'\xff'])
def test_malformed_redirect(
    call_did_resolver: _CallResolver, server: _Server, did: str, error: t.Type[AtProtocolError], location: bytes
) -> None:
    server.response = httpx.Response(302, headers=[(b'location', location)])

    with pytest.raises(error):
        call_did_resolver('resolve', did)


@pytest.mark.parametrize('method', ['resolve_atproto_key', 'resolve_atproto_data'])
@pytest.mark.parametrize('key_type', ['EcdsaSecp256r1VerificationKey2019', 'EcdsaSecp256k1VerificationKey2019'])
@pytest.mark.parametrize('key', ['z', '!', 'z0OIl', 'zzz', '\u00e9', 'f04' + 'ff' * 64, 'f02' + 'ff' * 32])
def test_malformed_signing_key(
    call_did_resolver: _CallResolver, server: _Server, method: str, key_type: str, key: str
) -> None:
    server.respond(_did_doc(key, key_type))

    with pytest.raises(AtprotoDataParseError, match='malformed'):
        call_did_resolver(method, _DID)


@pytest.mark.parametrize('key_type', ['EcdsaSecp256r1VerificationKey2019', 'Multikey'])
def test_oversized_signing_key(call_did_resolver: _CallResolver, server: _Server, key_type: str) -> None:
    server.respond(_did_doc('z' + '2' * 1_000_000, key_type))

    with pytest.raises(AtprotoDataParseError, match='malformed'):
        call_did_resolver('resolve_atproto_key', _DID)


@pytest.mark.parametrize('endpoint', [None, 1, [], {}, 'http://[', 'ftp://example.com', 'https://'])
def test_malformed_pds_endpoint(call_did_resolver: _CallResolver, server: _Server, endpoint: t.Any) -> None:
    service = {'id': '#atproto_pds', 'type': 'AtprotoPersonalDataServer', 'serviceEndpoint': endpoint}
    server.respond(_did_doc(alsoKnownAs=['at://example.com'], service=[service]))

    with pytest.raises(AtprotoDataParseError):
        call_did_resolver('resolve_atproto_data', _DID)


class _ForgetfulCache(DidInMemoryCache):
    """Loses an entry right after refreshing it, as if other DIDs had pushed it out."""

    @te.override
    def refresh(self, did: str, get_doc_callback: t.Callable[[], t.Optional[DidDocument]]) -> None:
        super().refresh(did, get_doc_callback)
        self.delete(did)


class _AsyncForgetfulCache(AsyncDidInMemoryCache):
    @te.override
    async def refresh(
        self, did: str, get_doc_callback: t.Callable[[], t.Coroutine[t.Any, t.Any, t.Optional[DidDocument]]]
    ) -> None:
        await super().refresh(did, get_doc_callback)
        await self.delete(did)


def test_stale_entry_evicted_during_refresh_is_resolved(server: _Server) -> None:
    server.respond(_did_doc())
    cache = _ForgetfulCache(stale_ttl=-1)
    cache.set(_DID, DidDocument.from_dict(_did_doc()))

    did_doc = DidResolver(cache=cache).resolve(_DID)

    assert did_doc is not None
    assert did_doc.id == _DID
    assert cache.get(_DID) is not None


@pytest.mark.asyncio
async def test_stale_entry_evicted_during_refresh_is_resolved_async(server: _Server) -> None:
    server.respond(_did_doc())
    cache = _AsyncForgetfulCache(stale_ttl=-1)
    await cache.set(_DID, DidDocument.from_dict(_did_doc()))

    did_doc = await AsyncDidResolver(cache=cache).resolve(_DID)

    assert did_doc is not None
    assert did_doc.id == _DID
    assert await cache.get(_DID) is not None


def test_stale_entry_is_refreshed_with_one_request(server: _Server) -> None:
    server.respond(_did_doc(alsoKnownAs=['at://new.example']))
    cache = DidInMemoryCache(stale_ttl=-1)
    cache.set(_DID, DidDocument.from_dict(_did_doc()))

    did_doc = DidResolver(cache=cache).resolve(_DID)

    assert did_doc is not None
    assert did_doc.get_handle() == 'new.example'
    assert len(server.urls) == 1


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def advance(self, seconds: int) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    clock = _Clock()
    monkeypatch.setattr(in_memory_cache, '_datetime_now', lambda: clock.now)

    return clock


_ResolveCached = t.Callable[..., t.Optional[DidDocument]]


@pytest.fixture(params=['sync', 'async'])
def resolve_cached(request: pytest.FixtureRequest, server: _Server, clock: _Clock) -> _ResolveCached:
    """Resolve a DID with one resolver that keeps its cache: stale after 100 seconds, expired after 1000."""
    if request.param == 'sync':
        return DidResolver(cache=DidInMemoryCache(100, 1000)).resolve

    resolver = AsyncDidResolver(cache=AsyncDidInMemoryCache(100, 1000))

    def resolve(did: str, force_refresh: bool = False) -> t.Optional[DidDocument]:
        return asyncio.run(resolver.resolve(did, force_refresh))

    return resolve


@pytest.mark.parametrize('did', [_DID, _DID_PLC])
@pytest.mark.parametrize('response', [httpx.Response(503), httpx.Response(200, content=b'<html></html>')])
def test_stale_document_is_served_when_refresh_fails(
    resolve_cached: _ResolveCached, server: _Server, clock: _Clock, did: str, response: httpx.Response
) -> None:
    server.respond({'id': did})
    did_doc = resolve_cached(did)

    server.response = response
    clock.advance(101)
    assert resolve_cached(did) is did_doc

    with pytest.raises(AtProtocolError):
        resolve_cached(did, force_refresh=True)

    clock.advance(900)
    server.urls.clear()
    with pytest.raises(AtProtocolError):
        resolve_cached(did)
    assert len(server.urls) == 1


@pytest.mark.parametrize('did', [_DID, _DID_PLC])
@pytest.mark.parametrize('status_code', [404, 410])
@pytest.mark.parametrize(('age', 'force_refresh'), [(101, False), (0, True)], ids=['stale', 'forced'])
def test_removed_did_is_forgotten(
    resolve_cached: _ResolveCached,
    server: _Server,
    clock: _Clock,
    did: str,
    status_code: int,
    age: int,
    force_refresh: bool,
) -> None:
    server.respond({'id': did})
    assert resolve_cached(did) is not None

    server.response = httpx.Response(status_code)
    clock.advance(age)
    assert resolve_cached(did, force_refresh=force_refresh) is None
    assert len(server.urls) == 2

    assert resolve_cached(did) is None
    assert len(server.urls) == 3


@pytest.mark.parametrize('did', [_DID, _DID_PLC])
@pytest.mark.parametrize('status_code', [404, 410])
def test_removed_did_is_not_found(
    call_did_resolver: _CallResolver, server: _Server, did: str, status_code: int
) -> None:
    server.response = httpx.Response(status_code)

    assert call_did_resolver('resolve', did) is None
    with pytest.raises(DidNotFoundError):
        call_did_resolver('ensure_resolve', did)


@pytest.mark.parametrize('status_code', [400, 401, 403, 451, 500, 503])
def test_other_status_of_did_web_is_an_outage(
    call_did_resolver: _CallResolver, server: _Server, status_code: int
) -> None:
    server.response = httpx.Response(status_code)

    with pytest.raises(DidWebResolverError, match=str(status_code)):
        call_did_resolver('resolve', _DID)


class _SizedCache(DidInMemoryCache):
    def __len__(self) -> int:
        return 0


class _AsyncSizedCache(AsyncDidInMemoryCache):
    def __len__(self) -> int:
        return 0


def test_empty_cache_with_a_length_is_used(server: _Server) -> None:
    server.respond({'id': _DID})
    cache, async_cache = _SizedCache(), _AsyncSizedCache()

    async def resolve() -> None:
        resolver = AsyncDidResolver(cache=async_cache)
        await resolver.resolve(_DID)
        await resolver.resolve(_DID)

    resolver = DidResolver(cache=cache)
    resolver.resolve(_DID)
    resolver.resolve(_DID)
    assert len(server.urls) == 1

    asyncio.run(resolve())
    assert len(server.urls) == 2

    server.response = httpx.Response(404)
    assert resolver.resolve(_DID, force_refresh=True) is None
    assert cache.get(_DID) is None


@pytest.mark.asyncio
@pytest.mark.parametrize('did', [_DID, _DID_PLC])
@pytest.mark.usefixtures('clock')
async def test_public_refresh_forgets_removed_did(server: _Server, did: str) -> None:
    cache, async_cache = DidInMemoryCache(), AsyncDidInMemoryCache()
    did_doc = DidDocument.from_dict({'id': did})
    cache.set(did, did_doc)
    await async_cache.set(did, did_doc)
    server.response = httpx.Response(404)

    DidResolver(cache=cache).refresh_cache(did)
    await AsyncDidResolver(cache=async_cache).refresh_cache(did)

    assert cache.get(did) is None
    assert await async_cache.get(did) is None


def test_unexpected_error_of_refresh_is_raised(
    resolve_cached: _ResolveCached, server: _Server, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.respond({'id': _DID})
    resolve_cached(_DID)

    def fail(*_: t.Any) -> None:
        raise ZeroDivisionError

    monkeypatch.setattr(_BaseResolver, 'validate_did_doc', fail)
    clock.advance(101)
    with pytest.raises(ZeroDivisionError):
        resolve_cached(_DID)


def test_failure_before_successful_refresh_does_not_count(server: _Server, clock: _Clock) -> None:
    server.respond({'id': _DID})
    resolver = DidResolver(cache=DidInMemoryCache(5, 1000))
    resolver.resolve(_DID)

    server.response = httpx.Response(503)
    clock.advance(6)
    resolver.resolve(_DID)

    server.respond({'id': _DID})
    clock.advance(1)
    resolver.resolve(_DID, force_refresh=True)
    server.urls.clear()

    clock.advance(6)
    resolver.resolve(_DID)
    assert len(server.urls) == 1


def test_failed_refresh_is_retried_after_delay(resolve_cached: _ResolveCached, server: _Server, clock: _Clock) -> None:
    server.respond({'id': _DID})
    resolve_cached(_DID)

    server.response = httpx.Response(503)
    clock.advance(101)
    for _ in range(3):
        resolve_cached(_DID)
    clock.advance(29)
    resolve_cached(_DID)
    assert len(server.urls) == 2

    server.respond({'id': _DID, 'alsoKnownAs': ['at://new.example']})
    clock.advance(2)
    did_doc = resolve_cached(_DID)

    assert did_doc is not None
    assert did_doc.get_handle() == 'new.example'
    assert len(server.urls) == 3


def test_failed_refresh_does_not_delay_other_dids(
    resolve_cached: _ResolveCached, server: _Server, clock: _Clock
) -> None:
    for did in (_DID, _DID_PLC):
        server.respond({'id': did})
        resolve_cached(did)

    server.response = httpx.Response(503)
    clock.advance(101)
    resolve_cached(_DID)
    resolve_cached(_DID_PLC)

    assert len(server.urls) == 4


def _resolve_handle(is_async: bool, handle: str, **options: t.Any) -> t.Optional[str]:
    if is_async:
        return asyncio.run(AsyncHandleResolver(**options).resolve(handle))

    return HandleResolver(**options).resolve(handle)


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize(
    'handle',
    [
        '',
        'localhost',
        'a#b',
        'example.com#b',
        'example.com/x',
        'example.com:8443',
        'user@example.com',
        'example.com\n',
        'example.com.',
        '\\300',
        '\\300.example.com',
        'b\u00fccher.example',
        '\ud800',
        '127.0.0.1',
        f'{"a" * 64}.example',
        f'{"a." * 126}example',
    ],
)
def test_handle_with_invalid_syntax_is_not_looked_up(
    server: _Server, monkeypatch: pytest.MonkeyPatch, is_async: bool, handle: str
) -> None:
    def fail(*_: t.Any, **__: t.Any) -> None:
        pytest.fail('DNS was asked')

    monkeypatch.setattr('dns.resolver.resolve', fail)
    monkeypatch.setattr('dns.asyncresolver.resolve', fail)

    assert _resolve_handle(is_async, handle) is None
    assert server.urls == []


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize(
    ('handle', 'options', 'did'),
    [
        ('Example.com', {}, _DID),
        ('pds.internal', {}, None),
        ('pds.internal', {'allow_private_network': True}, _DID),
        ('xn--a.example', {}, None),
    ],
)
def test_handle_from_well_known(
    server: _Server, is_async: bool, handle: str, options: t.Dict[str, t.Any], did: t.Optional[str]
) -> None:
    server.respond(f'{_DID}\n'.encode())

    assert _resolve_handle(is_async, handle, **options) == did
    assert len(server.urls) == (did is not None)


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize(
    'response',
    [
        httpx.Response(302, headers={'location': 'https://127.0.0.1/'}, content=_DID),
        httpx.Response(404, content=_DID),
        httpx.Response(200, content=_DID.encode() + b' ' * MAX_RESPONSE_SIZE),
        httpx.Response(200, content=b'\xff'),
        httpx.Response(200),
    ],
)
def test_handle_with_unusable_well_known(server: _Server, is_async: bool, response: httpx.Response) -> None:
    server.response = response

    assert _resolve_handle(is_async, 'example.com') is None
    assert len(server.urls) == 1


def test_undecodable_text_record_is_skipped() -> None:
    records = [TXT(IN, TXT_TYPE, [b'\xff']), TXT(IN, TXT_TYPE, [f'did={_DID}'.encode()])]

    assert HandleResolver._find_text_record(t.cast('t.Any', records)) == _DID
