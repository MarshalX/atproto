"""Limit of the size of a response, counted after decompression and before the data is in memory."""

import typing as t
import zlib

import httpx
import typing_extensions as te
from atproto_core._encodings import get_compressions

from atproto_client.exceptions import ResponseTooLargeError

#: Limit of the size of responses. ``'auto'`` limits only the methods that do not answer with a file.
MaxResponseSize = t.Union[int, te.Literal['auto'], None]

MAX_JSON_RESPONSE_SIZE: t.Final = 16 * 1024 * 1024

LIMIT_EXTENSION: t.Final = 'atproto_max_response_size'

#: The only encoding that can be decompressed in parts of a limited size with the standard library.
ACCEPTED_ENCODING: t.Final = 'gzip'

_GZIP_WINDOW_BITS: t.Final = zlib.MAX_WBITS | 16


def set_max_response_size(kwargs: t.Dict[str, t.Any], max_size: int) -> None:
    """Limit the size of the response in the arguments of an ``httpx`` request."""
    kwargs['extensions'] = {**(kwargs.get('extensions') or {}), LIMIT_EXTENSION: max_size}


class _LimitedDecoder:
    def __init__(self, response: httpx.Response, max_size: int) -> None:
        self._request = response.request
        self._max_size = max_size
        self._size_left = max_size
        self._decompressor = zlib.decompressobj(_GZIP_WINDOW_BITS) if self._is_compressed(response) else None

    def decode(self, chunk: bytes) -> bytes:
        if self._decompressor is not None:
            try:
                chunk = self._decompressor.decompress(chunk, self._size_left + 1)
            except zlib.error as e:
                raise httpx.DecodingError(str(e), request=self._request) from e

        self._size_left -= len(chunk)
        if self._size_left < 0:
            raise ResponseTooLargeError(self._max_size)

        return chunk

    def _is_compressed(self, response: httpx.Response) -> bool:
        compressions = get_compressions(response.headers)
        if compressions not in ([], [ACCEPTED_ENCODING]):
            raise httpx.DecodingError(f'Unexpected content encoding {compressions}', request=self._request)

        return bool(compressions)


class _LimitedStream(httpx.SyncByteStream):
    def __init__(self, stream: httpx.SyncByteStream, decoder: _LimitedDecoder) -> None:
        self._stream = stream
        self._decoder = decoder

    @te.override
    def __iter__(self) -> t.Iterator[bytes]:
        for chunk in self._stream:
            yield self._decoder.decode(chunk)

    @te.override
    def close(self) -> None:
        self._stream.close()


class _AsyncLimitedStream(httpx.AsyncByteStream):
    def __init__(self, stream: httpx.AsyncByteStream, decoder: _LimitedDecoder) -> None:
        self._stream = stream
        self._decoder = decoder

    @te.override
    async def __aiter__(self) -> t.AsyncIterator[bytes]:
        async for chunk in self._stream:
            yield self._decoder.decode(chunk)

    @te.override
    async def aclose(self) -> None:
        await self._stream.aclose()


def _create_decoder(response: httpx.Response) -> t.Optional[_LimitedDecoder]:
    max_size = response.request.extensions.get(LIMIT_EXTENSION)
    if max_size is None:
        return None

    decoder = _LimitedDecoder(response, max_size)
    # httpx would decompress the data once more
    response.headers.pop('content-encoding', None)
    return decoder


def limit_response(response: httpx.Response) -> None:
    """Response hook of ``httpx``. It runs before a body is read, also for redirects and repeated requests."""
    decoder = _create_decoder(response)
    if decoder is not None:
        response.stream = _LimitedStream(t.cast('httpx.SyncByteStream', response.stream), decoder)


async def limit_response_async(response: httpx.Response) -> None:
    """Asynchronous counterpart of :func:`limit_response`."""
    decoder = _create_decoder(response)
    if decoder is not None:
        response.stream = _AsyncLimitedStream(t.cast('httpx.AsyncByteStream', response.stream), decoder)
