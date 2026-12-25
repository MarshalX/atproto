import asyncio
import base64
import typing as t

import pytest
from atproto_server.auth.admin import AdminAuth, AdminCredentials, AsyncAdminAuth
from atproto_server.auth.base import any_of
from atproto_server.auth.bearer import AsyncBearerAuth, BearerAuth
from atproto_server.exceptions import AuthRequiredError, MissingCredentialsError
from atproto_server.http import Headers, XrpcRequest

_NSID = 'com.example.method'


def _build_request(authorization: t.Optional[str]) -> XrpcRequest:
    headers = Headers({} if authorization is None else {'Authorization': authorization})
    return XrpcRequest(method='GET', nsid=_NSID, headers=headers, read_chunk=lambda: b'')


def _build_basic(credentials: bytes) -> str:
    return f'Basic {base64.b64encode(credentials).decode("ASCII")}'


def _authenticate_admin(is_async: bool, authorization: t.Optional[str], *args: str) -> AdminCredentials:
    request = _build_request(authorization)
    if is_async:
        return asyncio.run(AsyncAdminAuth(*args).authenticate(request, _NSID))

    return AdminAuth(*args).authenticate(request, _NSID)


_KINDS = pytest.mark.parametrize('is_async', [False, True], ids=['sync', 'async'])


@_KINDS
@pytest.mark.parametrize(
    ('args', 'credentials'),
    [
        (('secret',), b'admin:secret'),
        (('se:cret',), b'admin:se:cret'),
        (('пароль', 'админ'), 'админ:пароль'.encode()),
    ],
)
def test_admin_auth_accepts_password(is_async: bool, args: t.Tuple[str, ...], credentials: bytes) -> None:
    username = credentials.decode('UTF-8').partition(':')[0]
    assert _authenticate_admin(is_async, _build_basic(credentials), *args) == AdminCredentials(username)


@_KINDS
@pytest.mark.parametrize(
    'authorization',
    [
        _build_basic(b'admin:wrong'),
        _build_basic(b'root:secret'),
        _build_basic(b'admin:'),
        _build_basic(b'admin'),
        _build_basic(b''),
        _build_basic(bytes([0xFF, 0x3A, 0xFE])),
        'Basic',
        'Basic !!!',
        'Basic é',
        'Basic ' + chr(0xD800),
    ],
)
def test_admin_auth_refuses_other_credentials(is_async: bool, authorization: str) -> None:
    with pytest.raises(AuthRequiredError) as exc_info:
        _authenticate_admin(is_async, authorization, 'secret')

    assert not isinstance(exc_info.value, MissingCredentialsError)
    assert exc_info.value.headers['www-authenticate'] == 'Basic realm="admin", charset="UTF-8"'


@_KINDS
@pytest.mark.parametrize('authorization', [None, '', 'Bearer abc'])
def test_admin_auth_reports_missing_credentials(is_async: bool, authorization: t.Optional[str]) -> None:
    with pytest.raises(MissingCredentialsError):
        _authenticate_admin(is_async, authorization, 'secret')


@pytest.mark.parametrize('args', [('',), ('secret', ''), ('secret', 'a:b')])
def test_admin_auth_refuses_bad_configuration(args: t.Tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match='must not be empty'):
        AdminAuth(*args)


def _find_user(token: str) -> t.Optional[str]:
    return {'good': 'alice', 'empty': ''}.get(token)


async def _find_user_async(token: str) -> t.Optional[str]:
    return _find_user(token)


def _authenticate_bearer(is_async: bool, authorization: t.Optional[str]) -> str:
    request = _build_request(authorization)
    if is_async:
        return asyncio.run(AsyncBearerAuth(_find_user_async).authenticate(request, _NSID))

    return BearerAuth(_find_user).authenticate(request, _NSID)


@_KINDS
def test_bearer_auth(is_async: bool) -> None:
    assert _authenticate_bearer(is_async, 'Bearer good') == 'alice'
    assert _authenticate_bearer(is_async, 'Bearer empty') == ''

    for authorization in ('Bearer bad', 'Bearer', 'Bearer '):
        with pytest.raises(AuthRequiredError) as exc_info:
            _authenticate_bearer(is_async, authorization)
        assert exc_info.value.headers['www-authenticate'] == 'Bearer error="InvalidToken"'

    with pytest.raises(MissingCredentialsError):
        _authenticate_bearer(is_async, None)


def test_bearer_auth_refuses_asynchronous_callback() -> None:
    callback: t.Any = _find_user_async
    with pytest.raises(TypeError, match='asynchronous'):
        BearerAuth(callback)

    pending: asyncio.Future[str] = asyncio.Future(loop=asyncio.new_event_loop())
    hidden: t.Any = BearerAuth(lambda _: pending)
    with pytest.raises(TypeError, match='asynchronous'):
        hidden.authenticate(_build_request('Bearer good'), _NSID)


def test_any_of_picks_scheme_of_request() -> None:
    auth = any_of(BearerAuth(_find_user), AdminAuth('secret'))

    assert auth.authenticate(_build_request('Bearer good'), _NSID) == 'alice'
    assert auth.authenticate(_build_request(_build_basic(b'admin:secret')), _NSID) == AdminCredentials('admin')

    with pytest.raises(AuthRequiredError) as exc_info:
        auth.authenticate(_build_request(_build_basic(b'admin:wrong')), _NSID)
    assert exc_info.value.headers['www-authenticate'].startswith('Basic')
