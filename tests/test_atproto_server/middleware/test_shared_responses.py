"""An application may return the same response or raise the same error every time."""

import typing as t

import pytest
from atproto_server import Context, XrpcResponse
from atproto_server.exceptions import XrpcServerError
from atproto_server.middleware import CORS, Cache, RateLimit, Window

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, failing, returning
from tests.test_atproto_server.middleware.helpers import create_request, create_server, serve

_ORIGIN: t.Final = 'https://a.example'


def _create(is_async: bool, constant: XrpcResponse) -> AnyServer:
    def answer(ctx: Context[object], call_next: object) -> XrpcResponse:
        return constant

    async def answer_async(ctx: Context[object], call_next: object) -> XrpcResponse:
        return constant

    middleware: t.List[t.Any] = [Cache(60), answer_async if is_async else answer]
    server = create_server(is_async)
    server.middleware(CORS([_ORIGIN], credentials=True))
    server.http_routes['/route'] = returning(constant)
    server.add(lexicons.PING, returning({}), middleware=middleware)
    return server


@pytest.mark.parametrize(('path', 'nsid'), [('/route', ''), (None, 'com.example.ping')])
def test_requests_do_not_affect_each_other(is_async: bool, path: t.Optional[str], nsid: str) -> None:
    constant = XrpcResponse.from_json({'a': 1})
    before = constant.headers.multi_items()
    server = _create(is_async, constant)

    def request(origin: str, method: str = 'GET', **headers: str) -> XrpcResponse:
        headers['origin'] = origin
        return serve(server, create_request(server, nsid, method=method, headers=headers), path)

    assert request(_ORIGIN).headers['access-control-allow-origin'] == _ORIGIN
    assert request(_ORIGIN, 'HEAD').body == b''
    request(_ORIGIN, **{'if-none-match': '*'})

    response = request('https://b.example')
    assert (response.status, response.body) == (200, b'{"a":1}')
    assert not {'access-control-allow-origin', 'access-control-allow-credentials'} & {*response.headers}
    assert (constant.status, constant.body, constant.headers.multi_items()) == (200, b'{"a":1}', before)


class _OwnError(XrpcServerError):
    """Takes other arguments than its base."""

    def __init__(self, reason: str, *, code: int) -> None:
        super().__init__(f'{reason} {code}', status=code, headers={'x-code': str(code)})
        self.code = code


def test_raised_error_does_not_change(is_async: bool) -> None:
    error = _OwnError('Wrong', code=418)
    server = create_server(is_async)
    middleware = [Cache(60), RateLimit(Window(3, 60), key='address'), RateLimit(Window(9, 60), key='address')]
    server.add(lexicons.PING, failing(error), middleware=middleware)

    def call(client: str) -> t.List[str]:
        response = serve(server, create_request(server, 'com.example.ping', client=client))
        assert response.headers['cache-control'] == 'no-store'
        assert (response.status, response.headers['x-code']) == (418, '418')
        return [response.headers['ratelimit-limit'], response.headers['ratelimit-remaining']]

    assert [call(client) for client in ('192.0.2.1', '192.0.2.1', '192.0.2.2')] == [
        ['3', '2'],
        ['3', '1'],
        ['3', '2'],
    ]
    assert error.headers == {'x-code': '418'}


def test_cache_does_not_change_a_raised_error(is_async: bool) -> None:
    error = _OwnError('Wrong', code=418)
    server = create_server(is_async)
    server.add(lexicons.PING, failing(error), middleware=[Cache(60)])

    response = serve(server, create_request(server, 'com.example.ping'))
    assert response.headers['cache-control'] == 'no-store'
    assert error.headers == {'x-code': '418'}


def test_error_with_added_headers_is_reported_once(is_async: bool, caplog: pytest.LogCaptureFixture) -> None:
    reported: t.List[Exception] = []

    def fail(ctx: Context[object]) -> t.NoReturn:
        try:
            raise KeyError('reason')
        except KeyError:
            raise _OwnError('Broken', code=503)  # noqa: B904

    def report(error: Exception, ctx: object) -> None:
        reported.append(error)

    server = create_server(is_async, on_error=report)
    server.add(lexicons.PING, fail, middleware=[Cache(60)])
    assert serve(server, create_request(server, 'com.example.ping')).status == 503

    (error,) = reported
    assert isinstance(error, _OwnError)
    assert (error.message, error.code) == ('Broken 503', 503)
    assert caplog.text.count('_OwnError: Broken 503') == 1
    assert "KeyError: 'reason'" in caplog.text
