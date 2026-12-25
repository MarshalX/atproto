"""Django REST Framework and Django Ninja next to XRPC in one project."""

import asyncio
import functools
import typing as t
from types import SimpleNamespace

import pytest
import typing_extensions as te
from atproto_server import XrpcRequest
from atproto_server.auth import Auth

from tests.test_atproto_server.conformance.app import DID, SECRET, AsyncTokenAuth, TokenAuth
from tests.test_atproto_server.ext.django_project import configure, use_urls
from tests.test_atproto_server.ext.helpers import CREDENTIALS, create_server

pytest.importorskip('django')
configure()
pytest.importorskip('rest_framework')
pytest.importorskip('ninja')

from atproto_server.ext.django import mount_xrpc, require_auth  # noqa: E402
from django.test import AsyncClient, Client  # noqa: E402
from django.urls import path  # noqa: E402

BAD_CREDENTIALS: t.Final = {'authorization': f'Bearer {SECRET}'}


def _find_user(did: str) -> SimpleNamespace:
    return SimpleNamespace(is_authenticated=True, username=did)


def _find_key(request: t.Any) -> t.Optional[str]:
    key: t.Optional[str] = request.GET.get('key')
    return key


class NsidAuth(Auth[str]):
    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return nsid


def _create_rest_patterns() -> t.List[t.Any]:
    from atproto_server.ext import django_rest_framework
    from rest_framework.decorators import api_view, authentication_classes
    from rest_framework.response import Response

    maybe = django_rest_framework.authentication(TokenAuth().optional(), get_user=_find_user, lxm='com.example.me')

    @api_view(['GET'])
    @authentication_classes([maybe])
    def show_maybe(request: t.Any) -> Response:
        return Response({'user': str(request.user), 'auth': request.auth})

    @api_view(['GET'])
    @authentication_classes(
        [django_rest_framework.authentication(NsidAuth(), get_user=_find_user, lxm='com.example.me')]
    )
    def show_rest_lxm(request: t.Any) -> Response:
        return Response({'lxm': request.auth})

    return [path('rest/maybe', show_maybe), path('rest/lxm', show_rest_lxm)]


def _create_ninja_patterns() -> t.List[t.Any]:
    from atproto_server.ext import django_ninja
    from ninja import NinjaAPI

    api = NinjaAPI(urls_namespace='more')
    described_api = NinjaAPI(urls_namespace='described')
    django_ninja.add_error_handlers(described_api)

    @described_api.get('/me', auth=django_ninja.authentication(TokenAuth()))
    def show_described(request: t.Any) -> t.Dict[str, str]:
        return {'user': request.auth}

    @described_api.get('/key', auth=_find_key)
    def show_with_key(request: t.Any) -> t.Dict[str, str]:
        return {'user': request.auth}

    @api.get('/either', auth=[django_ninja.authentication(TokenAuth()), _find_key])
    def show_either(request: t.Any) -> t.Dict[str, str]:
        return {'user': request.auth}

    @api.get('/lxm', auth=django_ninja.authentication(NsidAuth(), lxm='com.example.me'))
    def show_lxm(request: t.Any) -> t.Dict[str, str]:
        return {'lxm': request.auth}

    return [path('more/', api.urls), path('described/', described_api.urls)]


@functools.cache
def _create_patterns() -> t.List[t.Any]:
    from atproto_server.ext import django_ninja, django_rest_framework
    from ninja import NinjaAPI
    from rest_framework.decorators import api_view, authentication_classes, permission_classes
    from rest_framework.permissions import IsAuthenticated
    from rest_framework.response import Response

    @api_view(['GET', 'POST'])
    @authentication_classes([django_rest_framework.authentication(TokenAuth(), get_user=_find_user)])
    @permission_classes([IsAuthenticated])
    def show_with_class(request: t.Any) -> Response:
        return Response({'user': request.user.username, 'auth': request.auth})

    @api_view(['GET'])
    @require_auth(TokenAuth())
    def show_with_decorator(request: t.Any, user: str) -> Response:
        return Response({'user': user})

    api = NinjaAPI(urls_namespace='tests')

    @api.get('/me', auth=django_ninja.authentication(TokenAuth()))
    def show_in_ninja(request: t.Any, count: int = 1) -> t.Dict[str, t.Any]:
        return {'user': request.auth, 'count': count}

    @api.get('/async', auth=django_ninja.authentication(AsyncTokenAuth()))
    async def show_in_async_ninja(request: t.Any) -> t.Dict[str, str]:
        return {'user': request.auth}

    patterns: t.List[t.Any] = [
        path('rest/class', show_with_class),
        path('rest/decorator', show_with_decorator),
        path('ninja/', api.urls),
        *_create_rest_patterns(),
        *_create_ninja_patterns(),
    ]
    mount_xrpc(patterns, create_server())
    return patterns


@pytest.fixture
def client() -> t.Iterator[Client]:
    with use_urls(_create_patterns):
        yield Client(enforce_csrf_checks=True)


def test_xrpc_lives_next_to_them(client: Client) -> None:
    assert client.get('/xrpc/com.example.ping').json() == {'message': 'pong'}
    assert client.generic('POST', '/xrpc/com.example.touch').status_code == 200


def test_authentication_class(client: Client) -> None:
    good = client.get('/rest/class', headers=CREDENTIALS)
    post = client.post('/rest/class', headers=CREDENTIALS)
    missing = client.get('/rest/class')
    bad = client.get('/rest/class', headers=BAD_CREDENTIALS)

    assert good.json() == {'user': DID, 'auth': DID}
    assert post.status_code == 200
    assert (missing.status_code, missing.headers['www-authenticate']) == (401, 'Bearer')
    assert (bad.status_code, bad.headers['www-authenticate']) == (401, 'Bearer')
    assert bad.json() == {'error': 'InvalidToken', 'message': 'Unknown token'}


def test_decorator_in_rest_framework(client: Client) -> None:
    assert client.get('/rest/decorator', headers=CREDENTIALS).json() == {'user': DID}
    assert client.get('/rest/decorator').json()['error'] == 'AuthenticationRequired'


def test_ninja(client: Client) -> None:
    good = client.get('/ninja/me?count=2', headers=CREDENTIALS)
    bad = client.get('/ninja/me', headers=BAD_CREDENTIALS)

    assert good.json() == {'user': DID, 'count': 2}
    assert client.get('/ninja/me').status_code == 401
    assert (bad.status_code, bad.json()) == (401, {'detail': 'Unknown token'})


def test_token_is_issued_for_the_method(client: Client) -> None:
    assert client.get('/more/lxm').json() == {'lxm': 'com.example.me'}
    assert client.get('/rest/lxm').json() == {'lxm': 'com.example.me'}


def test_optional_credentials_in_rest_framework(client: Client) -> None:
    assert client.get('/rest/maybe', headers=CREDENTIALS).json()['auth'] == DID
    assert client.get('/rest/maybe').json() == {'user': 'AnonymousUser', 'auth': None}


def test_ninja_tries_the_next_authentication(client: Client) -> None:
    assert client.get('/more/either', headers=CREDENTIALS).json() == {'user': DID}
    assert client.get('/more/either?key=a').json() == {'user': 'a'}
    assert client.get('/more/either?key=a', headers=BAD_CREDENTIALS).status_code == 401
    assert client.get('/more/either').status_code == 401


def test_ninja_with_error_handlers(client: Client) -> None:
    missing = client.get('/described/me')
    bad = client.get('/described/me', headers=BAD_CREDENTIALS)

    assert (missing.status_code, missing.headers['www-authenticate']) == (401, 'Bearer')
    assert missing.json()['error'] == 'AuthenticationRequired'
    assert (bad.status_code, bad.headers['www-authenticate']) == (401, 'Bearer')
    assert bad.json() == {'error': 'InvalidToken', 'message': 'Unknown token'}
    assert client.get('/described/key').json() == {'detail': 'Unauthorized'}


@pytest.mark.usefixtures('client')
def test_asynchronous_ninja() -> None:
    async def get(headers: t.Dict[str, str]) -> t.Tuple[int, t.Any]:
        response = await AsyncClient().get('/ninja/async', headers=headers)
        return response.status_code, response.json()

    assert asyncio.run(get(CREDENTIALS)) == (200, {'user': DID})
    assert asyncio.run(get({}))[0] == 401
