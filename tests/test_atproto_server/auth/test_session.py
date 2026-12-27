import asyncio
import time
import typing as t

import httpx
import pytest
from atproto_client import AsyncClient, Client, models
from atproto_client.request import AsyncRequest, Request
from atproto_crypto.algs import P256, Secp256k1
from atproto_crypto.did import private_key_to_did_key
from atproto_server.auth.jwt import parse_jwt, verify_jwt
from atproto_server.auth.session import ServiceSession, create_service_jwt
from cryptography.hazmat.primitives.asymmetric import ec

from tests.test_atproto_server.auth.token_builder import AUD, ISS, LXM

_SERVICE = f'{AUD}#svc'
_BASE_URL = 'https://api.example.com'
_HANDLE_NSID = 'com.atproto.identity.resolveHandle'
_PRIVATE_KEY = ec.generate_private_key(ec.SECP256K1())


@pytest.mark.usefixtures('clock')
@pytest.mark.parametrize('algorithm', [P256(), Secp256k1()], ids=['p256', 'k256'])
def test_create_service_jwt(algorithm: t.Union[P256, Secp256k1]) -> None:
    private_key = ec.generate_private_key(algorithm.curve)
    did_key = private_key_to_did_key(private_key)

    token = create_service_jwt(iss=ISS, aud=_SERVICE, lxm=LXM, private_key=private_key, key_id='#my_key')
    payload = verify_jwt(token, lambda _, __: did_key, _SERVICE, lxm=LXM, max_age=60)

    assert parse_jwt(token)[2] == {'typ': 'JWT', 'alg': algorithm.NAME, 'kid': '#my_key'}
    assert payload.iss == ISS
    assert payload.jti
    assert payload.iat is not None
    assert payload.exp == payload.iat + 60
    assert payload.iat == time.time()


def test_create_service_jwt_leaves_out_default_key_id() -> None:
    token = create_service_jwt(iss=ISS, aud=AUD, lxm=LXM, private_key=_PRIVATE_KEY)
    assert 'kid' not in parse_jwt(token)[2]


@pytest.mark.parametrize(
    'arguments', [{'iss': 'me'}, {'iss': _SERVICE}, {'aud': ''}, {'aud': 'api'}, {'lxm': ''}, {'lifetime': 0}]
)
def test_create_service_jwt_refuses_bad_arguments(arguments: t.Dict[str, t.Any]) -> None:
    valid: t.Dict[str, t.Any] = {'iss': ISS, 'aud': AUD, 'lxm': LXM, 'private_key': _PRIVATE_KEY}
    with pytest.raises(ValueError, match='must be'):
        create_service_jwt(**{**valid, **arguments})


class _Server:
    def __init__(self) -> None:
        self.requests: t.List[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={'did': ISS})

    @property
    def tokens(self) -> t.List[t.Optional[str]]:
        return [request.headers.get('authorization') for request in self.requests]


@pytest.fixture
def session() -> ServiceSession:
    return ServiceSession(iss=ISS, aud=_SERVICE, private_key=_PRIVATE_KEY)


def _assert_fresh_tokens(server: _Server) -> None:
    did_key = private_key_to_did_key(_PRIVATE_KEY)
    ids: t.Set[t.Optional[str]] = set()

    for authorization in server.tokens:
        assert authorization is not None
        token = authorization[len('Bearer ') :]
        ids.add(verify_jwt(token, lambda _, __: did_key, _SERVICE, lxm=_HANDLE_NSID).jti)

    assert len(ids) == 2


def test_client_calls_service(session: ServiceSession) -> None:
    server = _Server()
    client = Client(_BASE_URL, Request(transport=server.transport, auth=session))

    for _ in range(2):
        client.com.atproto.identity.resolve_handle(models.ComAtprotoIdentityResolveHandle.Params(handle='a.example'))

    _assert_fresh_tokens(server)


def test_async_client_calls_service(session: ServiceSession) -> None:
    server = _Server()

    async def call_twice() -> None:
        client = AsyncClient(_BASE_URL, AsyncRequest(transport=server.transport, auth=session))
        for _ in range(2):
            await client.com.atproto.identity.resolve_handle(
                models.ComAtprotoIdentityResolveHandle.Params(handle='a.example')
            )

    asyncio.run(call_twice())
    _assert_fresh_tokens(server)


def test_session_leaves_other_requests_alone(session: ServiceSession) -> None:
    server = _Server()
    with httpx.Client(transport=server.transport, auth=session) as client:
        client.get(f'{_BASE_URL}/.well-known/did.json')
        client.get(f'{_BASE_URL}/xrpc/{LXM}', headers={'Authorization': 'Bearer own'})

    assert server.tokens == [None, 'Bearer own']


def test_session_token_does_not_follow_redirect_to_other_host(session: ServiceSession) -> None:
    requests: t.List[httpx.Request] = []

    def redirect(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.host == 'api.example.com':
            return httpx.Response(307, headers={'location': f'https://evil.example.com/xrpc/{LXM}'})
        return httpx.Response(200)

    with httpx.Client(transport=httpx.MockTransport(redirect), auth=session, follow_redirects=True) as client:
        client.get(f'{_BASE_URL}/xrpc/{LXM}')

    assert ['authorization' in request.headers for request in requests] == [True, False]
