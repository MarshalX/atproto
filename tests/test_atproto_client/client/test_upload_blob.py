import typing as t

import httpx
import pytest
from atproto_client.client.async_client import AsyncClient
from atproto_client.client.client import Client
from atproto_client.request import AsyncRequest, Request

_CID = 'bafkreianhzns7lmcgdx3i7tc36gkjcusna27tda4murvbyoe4tp6e3mmgu'
_BLOB = {'$type': 'blob', 'ref': {'$link': _CID}, 'mimeType': 'image/png', 'size': 1}

_CASES = [
    (None, 'application/octet-stream'),
    ('image/png', 'image/png'),
    ('application/json', 'application/json'),
]


class _Recorder:
    def __init__(self) -> None:
        self.requests: t.List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={'blob': _BLOB})


@pytest.fixture
def recorder() -> _Recorder:
    return _Recorder()


@pytest.fixture
def client(recorder: _Recorder) -> Client:
    return Client(request=Request(transport=httpx.MockTransport(recorder)))


@pytest.mark.parametrize(('mime_type', 'expected'), _CASES)
def test_upload_blob_content_type(
    client: Client, recorder: _Recorder, mime_type: t.Optional[str], expected: str
) -> None:
    client.request.add_additional_header('Authorization', 'Bearer access')

    client.upload_blob(b'{"a":  1}', mime_type=mime_type)

    (request,) = recorder.requests
    assert request.headers['Content-Type'] == expected
    assert request.headers['Authorization'] == 'Bearer access'
    assert request.content == b'{"a":  1}'


@pytest.mark.asyncio
@pytest.mark.parametrize(('mime_type', 'expected'), _CASES)
async def test_async_upload_blob_content_type(recorder: _Recorder, mime_type: t.Optional[str], expected: str) -> None:
    client = AsyncClient(request=AsyncRequest(transport=httpx.MockTransport(recorder)))

    await client.upload_blob(b'{"a":  1}', mime_type=mime_type)

    (request,) = recorder.requests
    assert request.headers['Content-Type'] == expected
    assert request.content == b'{"a":  1}'


def test_low_level_upload_blob_sends_a_concrete_content_type(client: Client, recorder: _Recorder) -> None:
    client.com.atproto.repo.upload_blob(b'x')

    assert recorder.requests[0].headers['Content-Type'] == 'application/octet-stream'


def test_low_level_upload_blob_keeps_the_content_type_of_the_user(client: Client, recorder: _Recorder) -> None:
    client.com.atproto.repo.upload_blob(b'x', headers={'content-type': 'text/vtt'})

    assert recorder.requests[0].headers['Content-Type'] == 'text/vtt'


@pytest.mark.parametrize(('encoding', 'expected'), [('image/*', 'image/*'), ('video/mp4', 'video/mp4')])
def test_input_encoding(client: Client, recorder: _Recorder, encoding: str, expected: str) -> None:
    client.invoke_procedure('com.example.upload', data=b'x', input_encoding=encoding)

    assert recorder.requests[0].headers['Content-Type'] == expected
