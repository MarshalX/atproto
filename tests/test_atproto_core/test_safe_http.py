import asyncio
import gzip

import httpx
import pytest
from atproto_core._safe_http import (
    AsyncHttpClient,
    HttpClient,
    HttpRequestError,
    ResponseTooLargeError,
    UnsafeUrlError,
    is_public_address,
    is_safe_url,
)


@pytest.mark.parametrize('is_async', [False, True])
def test_response_size_can_be_set(is_async: bool) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=b'x' * int(request.url.path[1:])))

    def get_size(size: int) -> int:
        url = f'https://example.com/{size}'
        if is_async:
            response = asyncio.run(AsyncHttpClient(transport, max_response_size=10).request('GET', url))
        else:
            response = HttpClient(transport, max_response_size=10).request('GET', url)

        return len(response.content)

    assert get_size(10) == 10
    with pytest.raises(ResponseTooLargeError, match='larger than 10 bytes'):
        get_size(11)


@pytest.mark.parametrize('is_async', [False, True])
def test_malformed_redirect_is_a_failed_request(is_async: bool) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(302, headers={'location': 'https://xn--/'}))

    with pytest.raises(HttpRequestError, match='failed') as error:
        if is_async:
            asyncio.run(AsyncHttpClient(transport).request('GET', 'https://example.com'))
        else:
            HttpClient(transport).request('GET', 'https://example.com')

    assert not isinstance(error.value, (UnsafeUrlError, ResponseTooLargeError))


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('encoding', ['gzip', 'gzip, gzip', 'identity, GZIP', 'gzip, unknown', 'br', 'zstd'])
def test_compressed_response_is_refused(is_async: bool, encoding: str) -> None:
    requested = []

    def handle(request: httpx.Request) -> httpx.Response:
        requested.append(request.headers['accept-encoding'])
        body = httpx.ByteStream(gzip.compress(b'x' * 1000))
        plain = {'/plain': 'identity', '/empty': '', '/unknown': 'utf-8, identity'}
        return httpx.Response(200, headers={'content-encoding': plain.get(request.url.path, encoding)}, stream=body)

    def get(url: str) -> bytes:
        transport = httpx.MockTransport(handle)
        if is_async:
            return asyncio.run(AsyncHttpClient(transport).request('GET', url)).content

        return HttpClient(transport).request('GET', url).content

    with pytest.raises(HttpRequestError, match='compressed'):
        get('https://example.com/')
    for path in ('plain', 'empty', 'unknown'):
        assert get(f'https://example.com/{path}').startswith(b'\x1f\x8b')

    assert requested == ['identity'] * 4


@pytest.mark.parametrize(
    ('address', 'is_public'),
    [
        ('2606:4700::1111', True),
        ('2002:0808:0808::', True),
        ('2002:7f00:1::', False),
        ('2002:a00:1::1', False),
        ('fec0::1', False),
        ('feff::1', False),
    ],
)
def test_public_address(address: str, is_public: bool) -> None:
    assert is_public_address(address) is is_public


@pytest.mark.parametrize(
    'suffix',
    ['localhost', 'localdomain', 'local', 'internal', 'intranet', 'private', 'lan', 'home', 'corp', 'svc', 'home.arpa'],
)
def test_names_of_private_networks_are_not_safe(suffix: str) -> None:
    assert not is_safe_url(f'https://db.{suffix}/')
    assert not is_safe_url(f'https://db.{suffix}./')
    assert is_safe_url(f'https://db.{suffix}.example.com/')
