import asyncio
import hashlib
import json
import threading
import time
import typing as t
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
import typing_extensions as te
from atproto_crypto.algs import P256, Secp256k1
from atproto_identity.did.resolver import AsyncDidResolver, DidResolver
from atproto_server.auth.replay import (
    AsyncMemoryReplayStore,
    AsyncReplayStore,
    MemoryReplayStore,
    ReplayStore,
)
from atproto_server.auth.service import AsyncServiceAuth, ServiceAuth, ServiceCredentials
from atproto_server.exceptions import (
    AuthRequiredError,
    MissingCredentialsError,
    RateLimitedError,
    UpstreamError,
)
from atproto_server.http import Headers, XrpcRequest

from tests.test_atproto_server.auth.token_builder import AUD, ISS, LXM, Signer, build_jwt

_SERVICE = f'{AUD}#svc'
_WEB_ISS = 'did:web:caller.example.com'

_K256 = Signer(Secp256k1())
_K256_ROTATED = Signer(Secp256k1())
_P256 = Signer(P256())
_LABELER = Signer(P256())

_Keys = t.Dict[str, str]


def _get_multibase(signer: Signer) -> str:
    return signer.did_key[len('did:key:') :]


def _build_doc(did: str, keys: _Keys) -> t.Dict[str, t.Any]:
    methods = [
        {'id': f'{did}{key_id}', 'type': 'Multikey', 'controller': did, 'publicKeyMultibase': key}
        for key_id, key in keys.items()
    ]
    return {'id': did, 'verificationMethod': methods}


class _Directory:
    """Serves DID documents of the PLC directory and of did:web hosts."""

    def __init__(self) -> None:
        self.requests: t.List[str] = []
        self.delay = 0.0
        self.error: t.Optional[Exception] = None
        self._responses: t.Dict[str, t.Tuple[int, bytes]] = {}
        self._lock = threading.Lock()

    def set_response(self, did: str, status: int, content: bytes = b'') -> None:
        self._responses[_get_url(did)] = (status, content)

    def set_keys(self, did: str, keys: _Keys) -> None:
        self.set_response(did, 200, json.dumps(_build_doc(did, keys)).encode('UTF-8'))

    def _respond(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            self.requests.append(str(request.url))

        if self.error is not None:
            raise self.error

        status, content = self._responses.get(str(request.url), (404, b''))
        return httpx.Response(status, content=content)

    def handle(self, request: httpx.Request) -> httpx.Response:
        time.sleep(self.delay)
        return self._respond(request)

    async def handle_async(self, request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(self.delay)
        return self._respond(request)


def _get_url(did: str) -> str:
    if did.startswith('did:web:'):
        return f'https://{did[len("did:web:") :]}/.well-known/did.json'

    return f'https://plc.directory/{did}'


@pytest.fixture
def directory(monkeypatch: pytest.MonkeyPatch) -> _Directory:
    directory = _Directory()
    directory.set_keys(ISS, {'#atproto': _get_multibase(_K256)})

    transport = httpx.MockTransport(directory.handle)
    async_transport = httpx.MockTransport(directory.handle_async)
    client: t.Callable[..., httpx.Client] = httpx.Client
    async_client: t.Callable[..., httpx.AsyncClient] = httpx.AsyncClient

    def build_client(**kwargs: t.Any) -> httpx.Client:
        return client(**{**kwargs, 'transport': transport})

    def build_async_client(**kwargs: t.Any) -> httpx.AsyncClient:
        return async_client(**{**kwargs, 'transport': async_transport})

    monkeypatch.setattr(httpx, 'Client', build_client)
    monkeypatch.setattr(httpx, 'AsyncClient', build_async_client)
    return directory


def _build_request(*authorization: str) -> XrpcRequest:
    headers = Headers([('authorization', value) for value in authorization])
    return XrpcRequest(method='GET', nsid=LXM, headers=headers, read_chunk=lambda: b'')


_Outcome = t.Union[ServiceCredentials, Exception]


class _Kind(t.Protocol):
    """One of the two kinds of authentication, driven synchronously."""

    def create(self, audience: t.Any = AUD, **kwargs: t.Any) -> t.Any: ...

    def create_store(self, **kwargs: t.Any) -> t.Any: ...

    def check_all(self, auth: t.Any, tokens: t.Sequence[str]) -> t.List[_Outcome]: ...


class _Sync:
    def create(self, audience: t.Any = AUD, **kwargs: t.Any) -> ServiceAuth:
        return ServiceAuth(audience, **kwargs)

    def create_store(self, **kwargs: t.Any) -> MemoryReplayStore:
        return MemoryReplayStore(**kwargs)

    def check_all(self, auth: ServiceAuth, tokens: t.Sequence[str]) -> t.List[_Outcome]:
        def check(token: str) -> _Outcome:
            try:
                return auth.authenticate(_build_request(f'Bearer {token}'), LXM)
            except Exception as e:  # noqa: BLE001
                return e

        with ThreadPoolExecutor(len(tokens)) as executor:
            return list(executor.map(check, tokens))


class _Async:
    def create(self, audience: t.Any = AUD, **kwargs: t.Any) -> AsyncServiceAuth:
        return AsyncServiceAuth(audience, **kwargs)

    def create_store(self, **kwargs: t.Any) -> AsyncMemoryReplayStore:
        return AsyncMemoryReplayStore(**kwargs)

    def check_all(self, auth: AsyncServiceAuth, tokens: t.Sequence[str]) -> t.List[_Outcome]:
        async def check(token: str) -> _Outcome:
            try:
                return await auth.authenticate(_build_request(f'Bearer {token}'), LXM)
            except Exception as e:  # noqa: BLE001
                return e

        async def check_all() -> t.List[_Outcome]:
            return await asyncio.gather(*map(check, tokens))

        return asyncio.run(check_all())


@pytest.fixture(params=[_Sync(), _Async()], ids=['sync', 'async'])
def kind(request: pytest.FixtureRequest) -> _Kind:
    kind: _Kind = request.param
    return kind


def _authenticate(kind: _Kind, auth: t.Any, token: str) -> ServiceCredentials:
    (outcome,) = kind.check_all(auth, [token])
    if isinstance(outcome, Exception):
        raise outcome

    return outcome


def _assert_refused(kind: _Kind, auth: t.Any, token: str, code: str) -> None:
    with pytest.raises(AuthRequiredError) as exc_info:
        _authenticate(kind, auth, token)

    error = exc_info.value
    assert not isinstance(error, MissingCredentialsError)
    assert (error.status, error.error) == (401, 'AuthenticationRequired')
    assert error.headers['www-authenticate'] == f'Bearer error="{code}"'
    assert 'did:' not in error.message
    assert token not in str(error)


def test_accepts_valid_token(kind: _Kind, directory: _Directory) -> None:
    token = build_jwt(_K256)
    credentials = _authenticate(kind, kind.create(), token)

    assert (credentials.did, credentials.key_id) == (ISS, '#atproto')
    assert credentials.claims.lxm == LXM
    assert credentials.did_doc.id == ISS
    assert repr(credentials) == f"ServiceCredentials(did='{ISS}', key_id='#atproto')"


def test_accepts_did_web_issuer(kind: _Kind, directory: _Directory) -> None:
    directory.set_keys(_WEB_ISS, {'#atproto': _get_multibase(_P256)})
    assert _authenticate(kind, kind.create(), build_jwt(_P256, iss=_WEB_ISS)).did == _WEB_ISS


_NOW = int(time.time())


@pytest.mark.parametrize(
    ('code', 'header', 'claims'),
    [
        ('InvalidAudience', {}, {'aud': _SERVICE}),
        ('InvalidAudience', {}, {'aud': None}),
        ('BadJwtLexiconMethod', {}, {'lxm': 'app.bsky.feed.getFeed'}),
        ('BadJwtLexiconMethod', {}, {'lxm': None}),
        ('BadJwt', {}, {'exp': None}),
        ('JwtExpired', {}, {'exp': _NOW - 1000}),
        ('JwtNotYetValid', {}, {'iat': _NOW + 100_000}),
        ('JwtNotYetValid', {}, {'nbf': _NOW + 100_000}),
        ('JwtTooOld', {}, {'exp': _NOW + 100_000}),
        ('JwtTooOld', {}, {'iat': _NOW - 1000}),
        ('BadJwtIss', {}, {'iss': None}),
        ('BadJwtIss', {}, {'iss': f'{ISS}#atproto_labeler'}),
        ('BadJwtIss', {}, {'iss': _K256.did_key}),
        ('BadJwtIss', {}, {'iss': 'did:plc:short'}),
        ('BadJwtIss', {}, {'iss': 'did:example:abc'}),
        ('BadJwtKeyId', {'kid': '#atproto_label'}, {}),
        ('BadJwtKeyId', {'kid': ['#atproto']}, {}),
        ('BadJwtType', {'typ': 'at+jwt'}, {}),
        ('BadJwtType', {'typ': 'refresh+jwt'}, {}),
        ('BadJwtType', {'typ': 'dpop+jwt'}, {}),
        ('BadJwtSignature', {'alg': None}, {}),
        ('BadJwtSignature', {'alg': 'none'}, {}),
        ('BadJwt', {'crit': ['b64']}, {}),
    ],
)
def test_refuses_token_before_lookup(
    kind: _Kind, directory: _Directory, code: str, header: t.Dict[str, t.Any], claims: t.Dict[str, t.Any]
) -> None:
    _assert_refused(kind, kind.create(), build_jwt(_K256, header=header, **claims), code)
    assert directory.requests == []


@pytest.mark.parametrize('token', ['', 'garbage', 'a.b.c', 'é.é.é'])
def test_refuses_malformed_token(kind: _Kind, directory: _Directory, token: str) -> None:
    with pytest.raises(AuthRequiredError) as exc_info:
        _authenticate(kind, kind.create(), token)

    assert exc_info.value.headers['www-authenticate'] == 'Bearer error="BadJwt"'


@pytest.mark.parametrize('authorization', [(), ('',), ('Basic abc',), ('DPoP abc',), ('Bearerabc',)])
def test_reports_missing_credentials(authorization: t.Sequence[str], directory: _Directory) -> None:
    request = _build_request(*authorization)

    with pytest.raises(MissingCredentialsError) as exc_info:
        ServiceAuth(AUD).authenticate(request, LXM)

    assert exc_info.value.headers['www-authenticate'] == 'Bearer error="MissingBearer"'
    assert ServiceAuth(AUD).optional().authenticate(request, LXM) is None


def test_reads_authorization_header(directory: _Directory) -> None:
    auth, token = ServiceAuth(AUD), build_jwt(_K256)

    assert auth.authenticate(_build_request(f'bearer  {token} '), LXM).did == ISS
    with pytest.raises(AuthRequiredError, match='Repeated'):
        auth.optional().authenticate(_build_request(f'Bearer {token}', f'Bearer {token}'), LXM)


def test_accepts_any_listed_audience(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create([AUD, _SERVICE])

    for audience in (AUD, _SERVICE):
        _authenticate(kind, auth, build_jwt(_K256, aud=audience))

    _assert_refused(kind, auth, build_jwt(_K256, aud=f'{AUD}#other'), 'InvalidAudience')


@pytest.mark.parametrize(
    ('audience', 'kwargs'),
    [
        (None, {}),
        ('', {}),
        ([], {}),
        ([AUD, ''], {}),
        ('me.example.com', {}),
        (f'{AUD}#', {}),
        (AUD, {'key_ids': []}),
        (AUD, {'key_ids': '#atproto'}),
        (AUD, {'key_ids': ['atproto']}),
        (AUD, {'max_age': 0}),
        (AUD, {'leeway': -1}),
    ],
)
def test_refuses_bad_configuration(kind: _Kind, audience: t.Any, kwargs: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValueError, match=r'`|Expected a DID'):
        kind.create(audience, **kwargs)


def test_refuses_arguments_of_other_kind() -> None:
    sync_auth: t.Any = ServiceAuth
    async_auth: t.Any = AsyncServiceAuth

    with pytest.raises(TypeError, match='resolver'):
        sync_auth(AUD, resolver=AsyncDidResolver())
    with pytest.raises(TypeError, match='resolver'):
        async_auth(AUD, resolver=DidResolver())
    with pytest.raises(TypeError, match='replay_store'):
        sync_auth(AUD, replay_store=AsyncMemoryReplayStore())
    with pytest.raises(TypeError, match='replay_store'):
        async_auth(AUD, replay_store=MemoryReplayStore())


def test_issuer_service_is_removed_before_lookup(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create(allow_issuer_service=True)
    credentials = _authenticate(kind, auth, build_jwt(_K256, iss=f'{ISS}#my_service'))

    assert credentials.did == ISS
    assert credentials.claims.iss == f'{ISS}#my_service'
    assert directory.requests == [_get_url(ISS)]

    _assert_refused(kind, auth, build_jwt(_K256, iss=f'{_K256.did_key}#my_service'), 'BadJwtIss')


def test_uses_listed_key(kind: _Kind, directory: _Directory) -> None:
    directory.set_keys(ISS, {'#atproto': _get_multibase(_K256), '#atproto_label': _get_multibase(_LABELER)})
    auth = kind.create(key_ids=['#atproto', '#atproto_label'], allow_issuer_service=True)

    labeler = f'{ISS}#atproto_labeler'
    credentials = _authenticate(kind, auth, build_jwt(_LABELER, iss=labeler, header={'kid': '#atproto_label'}))
    assert credentials.key_id == '#atproto_label'
    for iss in (ISS, f'{ISS}#other'):
        _assert_refused(kind, auth, build_jwt(_LABELER, iss=iss, header={'kid': '#atproto_label'}), 'BadJwtKeyId')

    _authenticate(kind, auth, build_jwt(_K256))
    _authenticate(kind, auth, build_jwt(_K256, header={'kid': '#atproto'}))
    _assert_refused(kind, auth, build_jwt(_K256, iss=labeler, header={'kid': '#atproto_label'}), 'BadJwtSignature')
    _assert_refused(kind, auth, build_jwt(_K256, iss=labeler, header={'kid': '#atproto'}), 'BadJwtKeyId')


def test_labeler_issuer_needs_listed_label_key(kind: _Kind, directory: _Directory) -> None:
    directory.set_keys(ISS, {'#atproto': _get_multibase(_K256), '#atproto_label': _get_multibase(_LABELER)})
    token = build_jwt(_LABELER, iss=f'{ISS}#atproto_labeler')

    _assert_refused(kind, kind.create(allow_issuer_service=True), token, 'BadJwtKeyId')

    auth = kind.create(allow_issuer_service=True, key_ids=['#atproto', '#atproto_label'])
    assert _authenticate(kind, auth, token).key_id == '#atproto_label'


@pytest.mark.parametrize(
    'key',
    [None, '', 'zmalformed', 'z' + '1' * 2000, _get_multibase(_K256_ROTATED)],
    ids=['absent', 'empty', 'malformed', 'long', 'other'],
)
def test_refuses_token_without_matching_key(kind: _Kind, directory: _Directory, key: t.Optional[str]) -> None:
    directory.set_keys(ISS, {} if key is None else {'#atproto': key})

    _assert_refused(kind, kind.create(), build_jwt(_K256), 'BadJwtSignature')
    assert len(directory.requests) == 2


def test_refuses_alg_of_another_key_type(kind: _Kind, directory: _Directory) -> None:
    _assert_refused(kind, kind.create(), build_jwt(_K256, header={'alg': 'ES256'}), 'BadJwtSignature')


def test_caches_document(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create()
    for _ in range(3):
        _authenticate(kind, auth, build_jwt(_K256))

    assert len(directory.requests) == 1


def test_accepts_own_resolver(directory: _Directory) -> None:
    directory.set_keys(ISS, {})

    class Resolver(DidResolver):
        @te.override
        def resolve_without_validation(self, did: str) -> t.Dict[str, t.Any]:
            return _build_doc(did, {'#atproto': _get_multibase(_P256)})

    assert ServiceAuth(AUD, resolver=Resolver()).authenticate(_build_request(f'Bearer {build_jwt(_P256)}'), LXM)
    assert directory.requests == []


def test_concurrent_calls_resolve_did_once(kind: _Kind, directory: _Directory) -> None:
    directory.delay = 0.05
    outcomes = kind.check_all(kind.create(), [build_jwt(_K256)] * 10)

    assert all(isinstance(outcome, ServiceCredentials) for outcome in outcomes)
    assert len(directory.requests) == 1


def test_concurrent_calls_share_failure(kind: _Kind, directory: _Directory) -> None:
    directory.delay = 0.05
    directory.set_response(ISS, 404)
    outcomes = kind.check_all(kind.create(), [build_jwt(_K256)] * 10)

    assert all(isinstance(outcome, AuthRequiredError) for outcome in outcomes)
    assert len(directory.requests) == 1


def test_concurrent_calls_survive_key_rotation(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create()
    _authenticate(kind, auth, build_jwt(_K256))

    directory.delay = 0.05
    directory.set_keys(ISS, {'#atproto': _get_multibase(_K256_ROTATED)})
    outcomes = kind.check_all(auth, [build_jwt(_K256_ROTATED)] * 10)

    documents = [outcome.did_doc for outcome in outcomes if isinstance(outcome, ServiceCredentials)]
    assert len(documents) == 10
    assert {document.get_did_key() for document in documents} == {_K256_ROTATED.did_key}
    assert len(directory.requests) == 2


def test_bad_tokens_refetch_document_once_per_interval(
    kind: _Kind, directory: _Directory, monkeypatch: pytest.MonkeyPatch
) -> None:
    auth = kind.create()
    for _ in range(5):
        _assert_refused(kind, auth, build_jwt(_K256_ROTATED), 'BadJwtSignature')
    assert len(directory.requests) == 2

    _authenticate(kind, auth, build_jwt(_K256))
    assert len(directory.requests) == 2

    now = time.monotonic()
    monkeypatch.setattr(time, 'monotonic', lambda: now + 61)
    _assert_refused(kind, auth, build_jwt(_K256_ROTATED), 'BadJwtSignature')
    assert len(directory.requests) == 3


def _build_dids(count: int) -> t.List[str]:
    alphabet = 'abcdefghij'
    return [f'did:plc:{"a" * 22}{alphabet[index // 10]}{alphabet[index % 10]}' for index in range(count)]


def test_refetches_are_limited_overall(kind: _Kind, directory: _Directory) -> None:
    dids = _build_dids(10)
    for did in dids:
        directory.set_keys(did, {'#atproto': _get_multibase(_K256)})

    outcomes = kind.check_all(kind.create(refetches_per_minute=3), [build_jwt(_P256, iss=did) for did in dids])

    assert all(isinstance(outcome, AuthRequiredError) for outcome in outcomes)
    assert len(directory.requests) == 10 + 3


def test_invented_dids_do_not_flood_directory(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create(lookups_per_minute=5)
    _authenticate(kind, auth, build_jwt(_K256))

    outcomes = kind.check_all(auth, [build_jwt(_K256, iss=did) for did in _build_dids(20)])

    assert Counter(type(outcome) for outcome in outcomes) == {AuthRequiredError: 4, RateLimitedError: 16}
    assert len(directory.requests) == 5
    assert _authenticate(kind, auth, build_jwt(_K256)).did == ISS


def test_lookup_budget_recovers(kind: _Kind, directory: _Directory, monkeypatch: pytest.MonkeyPatch) -> None:
    auth = kind.create(lookups_per_minute=1)
    _assert_refused(kind, auth, build_jwt(_K256, iss=_build_dids(1)[0]), 'DidResolutionFailed')

    with pytest.raises(RateLimitedError):
        _authenticate(kind, auth, build_jwt(_K256))

    now = time.monotonic()
    monkeypatch.setattr(time, 'monotonic', lambda: now + 61)
    _authenticate(kind, auth, build_jwt(_K256))


@pytest.mark.parametrize(
    ('status', 'content'),
    [
        (404, b''),
        (410, b''),
        (400, b''),
        (200, b'not json'),
        (200, b'[]'),
        (200, b'{}'),
        (200, json.dumps({'id': _WEB_ISS}).encode('UTF-8')),
    ],
)
def test_unusable_identity_is_refused(kind: _Kind, directory: _Directory, status: int, content: bytes) -> None:
    directory.set_response(ISS, status, content)
    _assert_refused(kind, kind.create(), build_jwt(_K256), 'DidResolutionFailed')


@pytest.mark.parametrize('failure', [500, 503, 429, httpx.ConnectError('secret'), httpx.ReadTimeout('secret')])
def test_directory_outage_is_bad_gateway(
    kind: _Kind, directory: _Directory, failure: t.Union[int, Exception], monkeypatch: pytest.MonkeyPatch
) -> None:
    if isinstance(failure, int):
        directory.set_response(ISS, failure)
    else:
        directory.error = failure

    auth = kind.create()
    for _ in range(2):
        with pytest.raises(UpstreamError) as exc_info:
            _authenticate(kind, auth, build_jwt(_K256))

    assert exc_info.value.status == 502
    assert 'secret' not in str(exc_info.value)
    assert len(directory.requests) == 1

    directory.error = None
    directory.set_keys(ISS, {'#atproto': _get_multibase(_K256)})
    now = time.monotonic()
    monkeypatch.setattr(time, 'monotonic', lambda: now + 6)
    _authenticate(kind, auth, build_jwt(_K256))


@pytest.mark.parametrize('failure', [500, httpx.ConnectError('secret')])
def test_unreachable_did_web_is_refused(kind: _Kind, directory: _Directory, failure: t.Union[int, Exception]) -> None:
    if isinstance(failure, int):
        directory.set_response(_WEB_ISS, failure)
    else:
        directory.error = failure

    _assert_refused(kind, kind.create(), build_jwt(_K256, iss=_WEB_ISS), 'DidResolutionFailed')


def test_failed_refetch_does_not_block_known_caller(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create()
    _authenticate(kind, auth, build_jwt(_K256))

    directory.error = httpx.ConnectError('offline')
    with pytest.raises(UpstreamError):
        _authenticate(kind, auth, build_jwt(_K256_ROTATED))

    _assert_refused(kind, auth, build_jwt(_K256_ROTATED), 'BadJwtSignature')
    _authenticate(kind, auth, build_jwt(_K256))


def test_refuses_replayed_token(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create(replay_store=kind.create_store())
    token = build_jwt(_K256, jti='one')

    _authenticate(kind, auth, token)
    _assert_refused(kind, auth, token, 'NonceNotUnique')
    _authenticate(kind, auth, build_jwt(_K256, jti='two'))


def test_token_ids_of_issuers_do_not_collide(kind: _Kind, directory: _Directory) -> None:
    directory.set_keys(_WEB_ISS, {'#atproto': _get_multibase(_P256)})
    auth = kind.create(replay_store=kind.create_store())

    _authenticate(kind, auth, build_jwt(_K256, jti='one'))
    _authenticate(kind, auth, build_jwt(_P256, iss=_WEB_ISS, jti='one'))


@pytest.mark.parametrize('jti', [None, ''])
def test_replay_store_requires_token_id(kind: _Kind, directory: _Directory, jti: t.Optional[str]) -> None:
    token = build_jwt(_K256, jti=jti)

    _authenticate(kind, kind.create(), token)
    _assert_refused(kind, kind.create(replay_store=kind.create_store()), token, 'MissingJti')


def test_forged_token_does_not_use_up_id(kind: _Kind, directory: _Directory) -> None:
    store = kind.create_store()
    auth = kind.create(replay_store=store)

    _assert_refused(kind, auth, build_jwt(_K256_ROTATED, jti='one'), 'BadJwtSignature')
    assert len(store) == 0

    _authenticate(kind, auth, build_jwt(_K256, jti='one'))


def test_concurrent_replay_is_accepted_once(kind: _Kind, directory: _Directory) -> None:
    auth = kind.create(replay_store=kind.create_store())
    outcomes = kind.check_all(auth, [build_jwt(_K256, jti='one')] * 10)

    assert Counter(type(outcome) for outcome in outcomes) == {ServiceCredentials: 1, AuthRequiredError: 9}


def test_token_that_expires_during_the_check_is_refused(
    kind: _Kind, directory: _Directory, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = kind.create_store()
    auth = kind.create(replay_store=store)
    exp = int(time.time()) + 60
    token = build_jwt(_K256, exp=exp, jti='one')
    _authenticate(kind, auth, token)

    monkeypatch.setattr(time, 'time', lambda: exp + 3600)
    _assert_refused(kind, auth, token, 'JwtExpired')


def test_asynchronous_store_of_a_sync_server_accepts_nothing(directory: _Directory) -> None:
    async def add(key: str, expires_at: float) -> bool:
        return True

    store = MemoryReplayStore()
    setattr(store, 'add', add)  # noqa: B010
    with pytest.raises(TypeError, match='asynchronous'):
        _authenticate(_Sync(), ServiceAuth(AUD, replay_store=store), build_jwt(_K256, jti='one'))


def test_replay_store_gets_bounded_key_and_expiration(directory: _Directory) -> None:
    calls: t.List[t.Tuple[str, float]] = []

    class SyncStore(ReplayStore):
        def add(self, key: str, expires_at: float) -> bool:
            calls.append((key, expires_at))
            return True

    class AsyncStore(AsyncReplayStore):
        async def add(self, key: str, expires_at: float) -> bool:
            calls.append((key, expires_at))
            return True

    exp = int(time.time()) + 60
    token = build_jwt(_K256, exp=exp, jti='x' * 5000)
    _authenticate(_Sync(), ServiceAuth(AUD, leeway=7, replay_store=SyncStore()), token)
    _authenticate(_Async(), AsyncServiceAuth(AUD, leeway=7, replay_store=AsyncStore()), token)

    key = hashlib.sha256(f'{ISS} {"x" * 5000}'.encode()).hexdigest()
    assert calls == [(key, exp + 7)] * 2


def test_in_memory_replay_store_forgets_expired_entries(monkeypatch: pytest.MonkeyPatch) -> None:
    store = MemoryReplayStore()
    now = time.time()

    assert store.add('a', now + 10)
    assert store.add('b', now + 100)
    assert not store.add('a', now + 10)

    monkeypatch.setattr(time, 'time', lambda: now + 50)
    assert not store.add('b', now + 100)
    assert len(store) == 1


def test_in_memory_replay_store_is_bounded() -> None:
    store = MemoryReplayStore(max_entries=2)
    now = time.time()

    assert store.add('late', now + 100)
    assert store.add('early', now + 10)
    assert store.add('new', now + 50)

    assert len(store) == 2
    assert not store.add('late', now + 100)

    with pytest.raises(ValueError, match='max_entries'):
        MemoryReplayStore(0)
