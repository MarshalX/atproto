import typing as t

import pytest
import typing_extensions as te
from atproto_server import Context, Redirect, Reply, XrpcRequest
from atproto_server.auth import Auth
from atproto_server.exceptions import NotFoundError
from atproto_server.middleware import Cache

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, failing, returning
from tests.test_atproto_server.middleware.helpers import bearer, create_auth, create_server, read_all, send

PING: t.Final = 'com.example.ping'
PONG: t.Final = {'message': 'pong'}


def _create(is_async: bool, result: object = PONG, cache: t.Optional[Cache] = None, **options: t.Any) -> AnyServer:
    server = create_server(is_async)
    server.middleware(Cache(60) if cache is None else cache)
    server.add(lexicons.PING, result if callable(result) else returning(result), **options)
    return server


def test_public_answer(is_async: bool) -> None:
    server = _create(is_async)
    response = send(server, PING)

    assert response.headers['cache-control'] == 'public, max-age=60'
    assert response.headers['vary'] == 'Authorization, Cookie, atproto-accept-labelers, atproto-proxy'
    assert response.headers['etag'].startswith('W/"')
    assert send(server, PING, method='HEAD').headers['etag'] == response.headers['etag']
    assert send(_create(is_async, {'message': 'other'}), PING).headers['etag'] != response.headers['etag']


@pytest.mark.parametrize('headers', [bearer('did:plc:alice'), {'cookie': 'a=b'}, {'DPoP': 'proof'}])
def test_credentials_make_it_private(is_async: bool, headers: t.Dict[str, str]) -> None:
    server = _create(is_async, auth=create_auth(is_async).optional())

    assert send(server, PING, headers=headers).headers['cache-control'] == 'private, max-age=60'
    assert send(server, PING).headers['cache-control'] == 'public, max-age=60'


class _KeyAuth(Auth[str]):
    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return request.headers['x-api-key']


def test_credentials_in_another_header_make_it_private(is_async: bool) -> None:
    response = send(_create(is_async, auth=_KeyAuth()), PING, headers={'x-api-key': 'secret'})
    assert response.headers['cache-control'] == 'private, max-age=60'


def test_answer_with_a_cookie_is_private(is_async: bool) -> None:
    response = send(_create(is_async, Reply(PONG, headers={'set-cookie': 'a=b'})), PING)
    assert response.headers['cache-control'].startswith('private')


@pytest.mark.parametrize('template', ['{}', 'W/"x", {}', '*', '"a,b",{}'])
def test_known_answer_is_not_sent_again(is_async: bool, template: str) -> None:
    server = _create(is_async)
    etag = send(server, PING).headers['etag']

    for known in (etag, etag[2:]):
        response = send(server, PING, headers={'if-none-match': template.format(known)})
        assert (response.status, response.body) == (304, b'')
        assert response.headers['etag'] == etag
        assert {'cache-control', 'vary'} <= {*response.headers}
        assert not {'content-type', 'content-length'} & {*response.headers}


@pytest.mark.parametrize('known', ['"other"', 'garbage', '', '"'])
def test_another_answer_is_sent(is_async: bool, known: str) -> None:
    assert send(_create(is_async), PING, headers={'if-none-match': known}).status == 200


def test_errors_are_never_cached(is_async: bool) -> None:
    response = send(_create(is_async, failing(NotFoundError())), PING, headers={'if-none-match': '*'})

    assert response.status == 404
    assert response.headers['cache-control'] == 'no-store'
    assert 'etag' not in response.headers


def test_headers_of_the_handler_are_kept(is_async: bool) -> None:
    result = Reply(PONG, headers={'cache-control': 'public, max-age=5', 'etag': '"v1"', 'vary': 'authorization, X-A'})
    response = send(_create(is_async, result, Cache(60, vary=['Accept-Language'])), PING)

    assert response.headers['cache-control'] == 'public, max-age=5'
    assert response.headers['etag'] == '"v1"'
    assert response.headers['vary'] == (
        'authorization, X-A, Cookie, atproto-accept-labelers, atproto-proxy, Accept-Language'
    )
    assert 'etag' not in send(_create(is_async, Reply(PONG, headers={'cache-control': 'no-store'})), PING).headers


def test_cache_of_a_method_wins_over_the_server(is_async: bool) -> None:
    response = send(_create(is_async, middleware=[Cache(5)]), PING)
    assert response.headers.get_all('cache-control') == ['public, max-age=5']


def test_only_successful_queries_are_cached(is_async: bool) -> None:
    assert 'cache-control' not in send(_create(is_async, Redirect('https://a.example')), PING).headers

    server = create_server(is_async)
    server.middleware(Cache(60))
    server.add(lexicons.SAVE, returning({'text': 'a'}))
    headers = {'content-type': 'application/json'}
    response = send(server, 'com.example.save', 'folder=a', method='POST', body=b'{"text":"a"}', headers=headers)
    assert response.status == 200
    assert 'cache-control' not in response.headers


def test_stream_is_closed_when_the_client_knows_it(is_async: bool) -> None:
    closed: t.List[bool] = []
    streams: t.List[object] = []

    def download(_: object, __: Context[t.Any]) -> t.Any:
        def read() -> t.Iterator[bytes]:
            try:
                yield b'one'
                yield b'two'
            finally:
                closed.append(True)

        streams.append(read())
        return Reply(streams[-1], headers={'etag': '"v1"'})

    server = create_server(is_async)
    server.middleware(Cache(60))
    server.add(lexicons.DOWNLOAD, download)

    known = send(server, 'com.example.download', 'kind=a', headers={'if-none-match': '"v1"'})
    assert (known.status, known.body, closed) == (304, b'', [True])
    if not is_async:
        assert read_all(send(server, 'com.example.download', 'kind=a')) == b'onetwo'
