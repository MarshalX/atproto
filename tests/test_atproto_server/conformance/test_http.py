import json
import typing as t

import httpx
import pytest

from tests.test_atproto_server.conformance import app as application
from tests.test_atproto_server.conformance.conftest import RunningApp
from tests.test_atproto_server.conformance.harness import Feature, needs

JSON: t.Final = {'content-type': 'application/json'}


def _assert_error(response: httpx.Response, status: int, error: str) -> str:
    assert response.status_code == status, response.text
    assert response.headers['content-type'] == 'application/json'

    body = response.json()
    assert set(body) == {'error', 'message'}
    assert body['error'] == error
    return str(body['message'])


def test_query_answers_with_json(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.ping')

    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/json'
    assert response.headers['content-length'] == str(len(response.content))
    assert response.json() == {'message': 'pong'}


def test_headers_come_from_the_reply_the_context_and_middleware(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.ping')

    assert response.headers['x-reply'] == 'one, two'
    assert response.headers['x-context'] == 'yes'
    assert response.headers['x-middleware'] == 'com.example.ping'


def test_request_is_converted(app: RunningApp) -> None:
    app.http.get('/xrpc/com.example.ping?a=b%20c&d', headers={'X-Custom': 'value'})
    (request,) = app.probe.requests

    assert request.method == 'GET'
    assert request.nsid == 'com.example.ping'
    assert request.query == 'a=b%20c&d'
    assert request.headers['x-custom'] == 'value'
    assert request.client == '127.0.0.1'
    assert request.url == f'{app.url}{app.mount}/xrpc/com.example.ping?a=b%20c&d'
    assert request.raw is not None


@pytest.mark.parametrize('path', ['com.example.ping/', 'com.example%2Eping', 'COM.Example.ping'])
def test_equal_paths(app: RunningApp, path: str) -> None:
    assert app.http.get(f'/xrpc/{path}').json() == {'message': 'pong'}


def test_name_of_a_method_is_case_sensitive(app: RunningApp) -> None:
    _assert_error(app.http.get('/xrpc/com.example.Ping'), 501, 'MethodNotImplemented')


def test_unknown_method(app: RunningApp) -> None:
    message = _assert_error(app.http.get('/xrpc/com.example.unknown'), 501, 'MethodNotImplemented')

    assert 'com.example.unknown' in message
    assert app.probe.errors == []


@pytest.mark.parametrize('path', ['nope', 'com.example', 'com.example.1', 'com.exa_mple.ping', '%FF.example.ping'])
def test_path_without_an_nsid(app: RunningApp, path: str) -> None:
    _assert_error(app.http.get(f'/xrpc/{path}'), 400, 'InvalidRequest')


@pytest.mark.parametrize(
    ('method', 'nsid', 'allowed'),
    [
        ('POST', 'com.example.ping', {'GET', 'HEAD'}),
        ('PUT', 'com.example.ping', {'GET', 'HEAD'}),
        ('GET', 'com.example.touch', {'POST'}),
        ('HEAD', 'com.example.touch', {'POST'}),
        ('DELETE', 'com.example.touch', {'POST'}),
    ],
)
def test_wrong_http_method(app: RunningApp, method: str, nsid: str, allowed: t.Set[str]) -> None:
    response = app.http.request(method, f'/xrpc/{nsid}')

    assert response.status_code == 405
    assert set(response.headers['allow'].split(', ')) == allowed
    if method != 'HEAD':
        _assert_error(response, 405, 'InvalidRequest')


def test_head_has_no_body(app: RunningApp) -> None:
    response = app.http.head('/xrpc/com.example.ping')

    assert response.status_code == 200
    assert response.content == b''
    assert response.headers['x-context'] == 'yes'


def test_head_runs_the_handler(app: RunningApp) -> None:
    response = app.http.head('/xrpc/com.example.fail?kind=missing')

    assert response.status_code == 404
    assert response.content == b''


def test_head_closes_a_stream(app: RunningApp) -> None:
    response = app.http.head('/xrpc/com.example.download?kind=endless&count=1000000')

    assert response.status_code == 200
    assert response.content == b''
    app.probe.wait_for('closed')


def test_subscription_over_http(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.subscribe?kind=count')

    _assert_error(response, 426, 'InvalidRequest')
    # headers of the connection belong to the server under WSGI
    if app.harness.is_async:
        assert response.headers['upgrade'] == 'websocket'


def test_health(app: RunningApp) -> None:
    assert app.http.get('/xrpc/_health').json() == {'status': 'ok'}
    assert app.http.head('/xrpc/_health').status_code == 200
    _assert_error(app.http.post('/xrpc/_health'), 405, 'InvalidRequest')


def test_http_route(app: RunningApp) -> None:
    response = app.http.get('/.well-known/did.json')

    assert response.status_code == 200
    assert response.json() == application.DID_DOCUMENT


def test_proxying_is_refused(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.ping', headers={'atproto-proxy': 'did:web:example.com#service'})

    assert 'atproto-proxy' in _assert_error(response, 501, 'MethodNotImplemented')


def test_parameters_are_typed(app: RunningApp) -> None:
    query = 'name=a%20b%2B+%F0%9F%A6%8B&pageLimit=7&flag=false&tags=x&numbers=-1&tags=y%26z&numbers=0'

    assert app.http.get(f'/xrpc/com.example.echo?{query}').json() == {
        'name': 'a b+ \N{BUTTERFLY}',
        'pageLimit': 7,
        'flag': False,
        'tags': ['x', 'y&z'],
        'numbers': [-1, 0],
    }


def test_defaults_apply_and_unknown_parameters_are_ignored(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.echo?name=a&unknown=1&unknown=2&page_limit=3')

    assert response.json() == {'name': 'a', 'pageLimit': 50}


@pytest.mark.parametrize(
    ('query', 'field'),
    [
        ('', 'name'),
        ('name=a&name=b', 'name'),
        ('name=a&pageLimit=0', 'pageLimit'),
        ('name=a&pageLimit=101', 'pageLimit'),
        ('name=a&pageLimit=ten', 'pageLimit'),
        ('name=a&pageLimit=1.0', 'pageLimit'),
        ('name=a&pageLimit=%2B1', 'pageLimit'),
        ('name=a&pageLimit=1_0', 'pageLimit'),
        ('name=a&pageLimit=%D9%A1', 'pageLimit'),
        ('name=a&numbers=99999999999999999999999', 'numbers'),
        ('name=a&flag=True', 'flag'),
        ('name=a&flag=1', 'flag'),
        ('name=a&tags=1&tags=2&tags=3&tags=4', 'tags'),
        ('name=a&actor=alice', 'actor'),
    ],
)
def test_invalid_parameter_is_named(app: RunningApp, query: str, field: str) -> None:
    message = _assert_error(app.http.get(f'/xrpc/com.example.echo?{query}'), 400, 'InvalidRequest')

    assert field in message


@pytest.mark.parametrize('query', ['name=%zz', 'name=%', 'name=%F', 'name=%ff', 'name=%ED%A0%80'])
def test_malformed_query_string(app: RunningApp, query: str) -> None:
    response = app.http.get(
        httpx.URL(app.url).copy_with(raw_path=f'{app.mount}/xrpc/com.example.echo?{query}'.encode())
    )

    _assert_error(response, 400, 'InvalidRequest')


def test_long_query_string(app: RunningApp) -> None:
    _assert_error(app.http.get(f'/xrpc/com.example.echo?name={"a" * 1_000}'), 414, 'InvalidRequest')


def test_rejected_values_are_not_echoed(app: RunningApp) -> None:
    query = app.http.get(f'/xrpc/com.example.echo?name=a&actor={application.SECRET}')
    body = app.http.post(
        '/xrpc/com.example.create',
        json={'text': 'a', 'author': application.SECRET, 'createdAt': application.SECRET},
    )

    assert application.SECRET not in query.text
    assert application.SECRET not in body.text
    assert 'author' in body.text
    assert 'createdAt' in body.text


def test_procedure_takes_parameters_and_json(app: RunningApp) -> None:
    response = app.http.post('/xrpc/com.example.save?folder=inbox', json={'text': 'Hi \N{BUTTERFLY}'})

    assert response.json() == {'folder': 'inbox', 'text': 'Hi \N{BUTTERFLY}'}


def test_procedure_without_anything(app: RunningApp) -> None:
    response = app.http.post('/xrpc/com.example.touch')

    assert response.status_code == 200
    assert response.content == b''
    app.probe.wait_for('touched')


@needs(Feature.UNTYPED_RESPONSE)
def test_response_without_a_body_has_no_content_type(app: RunningApp) -> None:
    assert 'content-type' not in app.http.post('/xrpc/com.example.touch').headers


@pytest.mark.parametrize('content_type', ['application/json; charset=utf-8', 'APPLICATION/JSON'])
def test_equal_content_types(app: RunningApp, content_type: str) -> None:
    response = app.http.post(
        '/xrpc/com.example.create', content=b'{"text":"a"}', headers={'content-type': content_type}
    )

    assert response.json() == {'text': 'a'}


@pytest.mark.parametrize(
    ('nsid', 'content_type'),
    [
        ('com.example.create', 'text/plain'),
        ('com.example.create', None),
        ('com.example.uploadImage', 'video/mp4'),
        ('com.example.uploadImage', 'image'),
        ('com.example.upload', 'nonsense'),
    ],
)
def test_wrong_content_type(app: RunningApp, nsid: str, content_type: t.Optional[str]) -> None:
    headers: t.Dict[str, str] = {} if content_type is None else {'content-type': content_type}
    response = app.http.post(f'/xrpc/{nsid}', content=b'{"text":"a"}', headers=headers)

    assert 'Content-Type' in _assert_error(response, 400, 'InvalidRequest')


@pytest.mark.parametrize(
    'body',
    [
        b'{',
        b'[]',
        b'null',
        b'"text"',
        b'{"text":"a"} {}',
        b'\xef\xbb\xbf{"text":"a"}',
        b'{"text":"\xff"}',
        b'{"text":"\\ud800"}',
        b'{"text":"a","\\udfff":1}',
        b'{"text":"a","text":"b"}',
        b'{"text":"a","extra":{"b":1,"b":2}}',
        b'{"text":"a","extra":{"b":NaN}}',
        b'{"text":"a","extra":{"b":-Infinity}}',
        b'{"text":"a","extra":{"b":1e999}}',
        b'{"text":"a","extra":{"b":' + b'9' * 1_000 + b'}}',
        b'{"text":"a","extra":' + b'[' * 900 + b']' * 900 + b'}',
        b'{"text":"a","extra":{"b":1.5}}',
        b'{"text":"a","extra":{"b":{"$link":"nope"}}}',
        b'{"text":"a","extra":{"b":{"$bytes":1}}}',
        b'{"text":"a","extra":{"$type":""}}',
        b'{"text":1}',
        b'{}',
        b'',
        b'{"text":"' + b'a' * 301 + b'"}',
    ],
)
def test_invalid_json_body(app: RunningApp, body: bytes) -> None:
    _assert_error(app.http.post('/xrpc/com.example.create', content=body, headers=JSON), 400, 'InvalidRequest')


def test_json_depth(app: RunningApp) -> None:
    def post(depth: int) -> httpx.Response:
        nested: t.Any = 'brackets in strings do not count: [[[[[[[[[[{{{{{{{{{{'
        for _ in range(depth - 1):
            nested = t.cast('t.Any', {'a': nested})

        return app.http.post('/xrpc/com.example.create', json={'text': 'a', 'extra': nested})

    assert post(application.JSON_DEPTH).status_code == 200
    assert 'deep' in _assert_error(post(application.JSON_DEPTH + 1), 400, 'InvalidRequest')


@pytest.mark.parametrize('content_type', ['image/png', 'application/octet-stream', None])
def test_raw_body(app: RunningApp, content_type: t.Optional[str]) -> None:
    headers: t.Dict[str, str] = {} if content_type is None else {'content-type': content_type}
    data = bytes(range(256)) * 700

    assert app.http.post('/xrpc/com.example.upload', content=data, headers=headers).json()['size'] == len(data)


def test_unexpected_body(app: RunningApp) -> None:
    query = app.http.request('GET', '/xrpc/com.example.ping', content=b'a')
    procedure = app.http.post('/xrpc/com.example.touch', content=b'a')

    _assert_error(query, 400, 'InvalidRequest')
    _assert_error(procedure, 400, 'InvalidRequest')


def test_compressed_body_is_refused(app: RunningApp) -> None:
    response = app.http.post('/xrpc/com.example.upload', content=b'a', headers={'content-encoding': 'gzip'})

    _assert_error(response, 415, 'InvalidRequest')


def test_credentials(app: RunningApp) -> None:
    url = '/xrpc/com.example.protected'
    missing = app.http.post(url, content=b'a')
    unknown = app.http.post(url, content=b'a', headers={'authorization': f'Bearer {application.SECRET}'})
    known = app.http.post(url, content=b'a', headers={'authorization': f'Bearer {application.TOKEN}'})

    _assert_error(missing, 401, 'AuthenticationRequired')
    _assert_error(unknown, 401, 'InvalidToken')
    assert missing.headers['www-authenticate'] == 'Bearer'
    assert application.SECRET not in unknown.text
    assert known.status_code == 200


def test_credentials_are_checked_before_the_body(app: RunningApp) -> None:
    response = app.http.post(
        '/xrpc/com.example.protected', content=b'a' * (application.RAW_LIMIT + 1), headers={'content-type': 'nonsense'}
    )

    _assert_error(response, 401, 'AuthenticationRequired')


def test_optional_credentials(app: RunningApp) -> None:
    url = '/xrpc/com.example.whoami'

    assert app.http.get(url).json() == {'message': 'anonymous'}
    assert app.http.get(url, headers={'authorization': f'Bearer {application.TOKEN}'}).json() == {
        'message': 'known',
        'actor': application.DID,
    }
    _assert_error(app.http.get(url, headers={'authorization': 'Bearer wrong'}), 401, 'InvalidToken')


@pytest.mark.parametrize(
    ('kind', 'status', 'error', 'message'),
    [
        ('invalid', 400, 'InvalidRequest', 'Wrong'),
        ('declared', 400, 'NoteLocked', 'Note is locked'),
        ('auth', 401, 'AuthenticationRequired', 'Log in'),
        ('forbidden', 403, 'Forbidden', 'Not yours'),
        ('missing', 404, 'NotFound', 'No such note'),
        ('mapped', 404, 'NotFound', 'Mapped'),
        ('status', 409, 'Conflict', 'Conflict'),
        ('large', 413, 'PayloadTooLarge', 'Too big'),
        ('rate', 429, 'RateLimitExceeded', 'Rate limit exceeded'),
        ('crash', 500, 'InternalServerError', 'Internal Server Error'),
        ('output', 500, 'InternalServerError', 'Internal Server Error'),
        ('header', 500, 'InternalServerError', 'Internal Server Error'),
        ('unavailable', 503, 'InternalServerError', 'Internal Server Error'),
        ('upstream', 502, 'UpstreamFailure', 'Upstream Failure'),
        ('client', 502, 'UpstreamFailure', 'Upstream Failure'),
    ],
)
def test_errors(app: RunningApp, kind: str, status: int, error: str, message: str) -> None:
    response = app.http.get(f'/xrpc/com.example.fail?kind={kind}')

    assert _assert_error(response, status, error) == message
    assert application.SECRET not in str(response.headers)
    assert 'x-injected' not in response.headers
    assert len(app.probe.errors) == (1 if status >= 500 else 0)


def test_rate_limit_headers(app: RunningApp) -> None:
    headers = app.http.get('/xrpc/com.example.fail?kind=rate').headers

    assert headers['ratelimit-limit'] == '10'
    assert headers['ratelimit-remaining'] == '0'
    assert headers['ratelimit-reset'] == '1700000000'
    assert headers['ratelimit-policy'] == '10;w=60'
    assert headers['retry-after'] == '7'


def test_secrets_are_not_logged(app: RunningApp, caplog: pytest.LogCaptureFixture) -> None:
    app.http.post(
        f'/xrpc/com.example.save?folder=a&token={application.TOKEN}',
        content=json.dumps({'text': [application.TOKEN]}).encode(),
        headers={**JSON, 'authorization': f'Bearer {application.TOKEN}'},
    )
    app.http.get(f'/xrpc/com.example.fail?kind=output&token={application.TOKEN}')

    messages = ''.join(caplog.handler.format(record) for record in caplog.records if record.name != 'httpx')
    assert 'com.example.fail' in messages
    assert application.TOKEN not in messages
    assert application.SECRET not in messages


def test_raw_output(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.download?kind=bytes')

    assert response.content == b'\x00\xff' * 10
    assert response.headers['content-type'] == 'image/png'
    assert response.headers['content-length'] == '20'


def test_file(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.download?kind=file')

    assert response.content == b'0123456789' * 20_000
    assert response.headers['content-type'] == 'video/mp4'
    assert response.headers['content-length'] == '200000'
    assert response.headers['x-file'] == 'yes'


def test_missing_file_is_an_internal_error(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.download?kind=no-file')

    _assert_error(response, 500, 'InternalServerError')
    assert application.SECRET not in response.text


def test_redirect(app: RunningApp) -> None:
    response = app.http.get('/xrpc/com.example.download?kind=redirect')

    assert response.status_code == 302
    assert response.headers['location'] == 'https://cdn.example.com/blob?a=b%20c'
