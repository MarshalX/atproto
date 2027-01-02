import asyncio
import functools
import threading
import typing as t

import pytest
from atproto_server import AsyncXrpcServer, XrpcRequest
from atproto_server.auth import AsyncAuth, Auth, any_of
from atproto_server.exceptions import (
    AuthRequiredError,
    ForbiddenError,
    InvalidTokenError,
    MissingCredentialsError,
)

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import call, make_request, returning


class HeaderAuth(Auth[str]):
    def __init__(self, header: str) -> None:
        self._header = header

    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        value = request.headers.get(self._header)
        if value is None:
            raise MissingCredentialsError
        if value == 'malformed':
            raise InvalidTokenError
        if value == 'bad':
            raise AuthRequiredError(f'Bad {self._header}')

        return value


class AsyncHeaderAuth(AsyncAuth[str]):
    def __init__(self, header: str) -> None:
        self._auth = HeaderAuth(header)

    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return self._auth.authenticate(request, nsid, params)


def _authenticate(auth: t.Any, **headers: str) -> t.Any:
    result = auth.authenticate(make_request('com.example.ping', headers=headers), 'com.example.ping')
    return asyncio.run(result) if isinstance(auth, AsyncAuth) else result


@pytest.fixture(params=[HeaderAuth, AsyncHeaderAuth])
def auth_type(request: pytest.FixtureRequest) -> t.Any:
    return request.param


def test_optional(auth_type: t.Any) -> None:
    auth = auth_type('a').optional()

    assert _authenticate(auth) is None
    assert _authenticate(auth, a='me') == 'me'
    with pytest.raises(AuthRequiredError, match='Bad a'):
        _authenticate(auth, a='bad')


def test_require(auth_type: t.Any) -> None:
    auth = auth_type('a').require('me'.__eq__)

    assert _authenticate(auth, a='me') == 'me'
    with pytest.raises(ForbiddenError):
        _authenticate(auth, a='you')
    with pytest.raises(MissingCredentialsError):
        _authenticate(auth)


def test_require_awaits_the_predicate() -> None:
    async def is_me(name: str) -> bool:
        await asyncio.sleep(0)
        return name == 'me'

    with pytest.raises(ForbiddenError):
        _authenticate(AsyncHeaderAuth('a').require(is_me), a='you')
    with pytest.raises(TypeError):
        HeaderAuth('a').require(t.cast('t.Any', is_me))


def test_require_refuses_a_hidden_asynchronous_predicate() -> None:
    async def is_me(name: str) -> bool:
        return name == 'me'

    class IsMe:
        async def __call__(self, name: str) -> bool:
            return name == 'me'

    for predicate in (IsMe(), functools.partial(is_me)):
        with pytest.raises(TypeError, match='asynchronous'):
            HeaderAuth('a').require(t.cast('t.Any', predicate))

    def is_me_later(name: str) -> t.Any:
        return is_me(name)

    auth = HeaderAuth('a').require(is_me_later)
    with pytest.raises(TypeError, match='asynchronous'):
        _authenticate(auth, a='you')


def test_any_of(auth_type: t.Any) -> None:
    auth: t.Any = any_of(auth_type('a'), auth_type('b'))

    assert _authenticate(auth, b='me') == 'me'
    assert _authenticate(auth, a='bad', b='me') == 'me'
    with pytest.raises(AuthRequiredError, match='Bad b'):
        _authenticate(auth, b='bad')
    with pytest.raises(MissingCredentialsError):
        _authenticate(auth)


def test_any_of_does_not_mix_kinds() -> None:
    with pytest.raises(TypeError):
        any_of(t.cast('t.Any', HeaderAuth('a')), AsyncHeaderAuth('b'))


def test_malformed_token(auth_type: t.Any) -> None:
    with pytest.raises(AuthRequiredError) as error:
        _authenticate(auth_type('a').optional(), a='malformed')

    assert error.value.error == 'InvalidToken'


def test_blocking_checks_of_an_async_server_run_in_threads() -> None:
    threads: t.List[threading.Thread] = []

    class ThreadAuth(Auth[str]):
        def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
            threads.append(threading.current_thread())
            return 'me'

    def is_allowed(_: str) -> bool:
        threads.append(threading.current_thread())
        return True

    server = AsyncXrpcServer()
    server.add(lexicons.PING, returning({'message': ''}), auth=ThreadAuth())
    assert call(server, 'com.example.ping').status == 200
    assert _authenticate(AsyncHeaderAuth('a').require(is_allowed), a='me') == 'me'

    assert len(threads) == 2
    assert threading.current_thread() not in threads
