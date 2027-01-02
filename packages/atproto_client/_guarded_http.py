"""Transports for a client whose server is chosen by a third party."""

import functools
import ssl
import typing as t
from contextlib import contextmanager

import httpcore
import httpx
import typing_extensions as te
from atproto_core._guarded_transport import (
    DEFAULT_LIMITS,
    AsyncGuardedTransport,
    ForbiddenAddressError,
    GuardedTransport,
    is_any_address,
)
from atproto_core._safe_http import is_public_address, is_safe_url

if t.TYPE_CHECKING:
    from atproto_core._guarded_transport import IsAllowed

    from atproto_client.client.auth import NetworkPolicy

_ERRORS: t.Final[t.Dict[t.Type[Exception], t.Type[httpx.TransportError]]] = {
    httpcore.ConnectTimeout: httpx.ConnectTimeout,
    httpcore.ReadTimeout: httpx.ReadTimeout,
    httpcore.WriteTimeout: httpx.WriteTimeout,
    httpcore.PoolTimeout: httpx.PoolTimeout,
    httpcore.ConnectError: httpx.ConnectError,
    httpcore.ReadError: httpx.ReadError,
    httpcore.WriteError: httpx.WriteError,
    httpcore.ProxyError: httpx.ProxyError,
    httpcore.UnsupportedProtocol: httpx.UnsupportedProtocol,
    httpcore.LocalProtocolError: httpx.LocalProtocolError,
    httpcore.RemoteProtocolError: httpx.RemoteProtocolError,
    ForbiddenAddressError: httpx.ConnectError,
    # older versions of httpcore let it escape
    ssl.SSLError: httpx.ConnectError,
}


@contextmanager
def _convert_errors(request: httpx.Request) -> t.Generator[None, None, None]:
    try:
        yield
    except tuple(_ERRORS) as e:
        error = next(_ERRORS[error_type] for error_type in _ERRORS if isinstance(e, error_type))
        raise error(str(e), request=request) from e


class _Stream(httpx.SyncByteStream):
    def __init__(self, stream: httpx.SyncByteStream, request: httpx.Request) -> None:
        self._stream = stream
        self._request = request

    @te.override
    def __iter__(self) -> t.Iterator[bytes]:
        with _convert_errors(self._request):
            yield from self._stream

    @te.override
    def close(self) -> None:
        self._stream.close()


class _AsyncStream(httpx.AsyncByteStream):
    def __init__(self, stream: httpx.AsyncByteStream, request: httpx.Request) -> None:
        self._stream = stream
        self._request = request

    @te.override
    async def __aiter__(self) -> t.AsyncIterator[bytes]:
        with _convert_errors(self._request):
            async for chunk in self._stream:
                yield chunk

    @te.override
    async def aclose(self) -> None:
        await self._stream.aclose()


@functools.cache
def _get_default_ssl_context(trust_env: bool) -> ssl.SSLContext:
    """Return a shared context, because loading the certificates takes longer than a request."""
    return httpx.create_ssl_context(trust_env=trust_env)


def _get_transport_options(client_kwargs: t.Mapping[str, t.Any]) -> t.Dict[str, t.Any]:
    trust_env = client_kwargs.get('trust_env', True)
    verify = client_kwargs.get('verify', True)
    cert = client_kwargs.get('cert')
    if verify is True and cert is None:
        ssl_context = _get_default_ssl_context(trust_env)
    else:
        ssl_context = httpx.create_ssl_context(verify=verify, cert=cert, trust_env=trust_env)

    return {
        'ssl_context': ssl_context,
        'limits': client_kwargs.get('limits', DEFAULT_LIMITS),
        'http1': client_kwargs.get('http1', True),
        'http2': client_kwargs.get('http2', False),
        'trust_env': trust_env,
    }


def _get_address_check(policy: 'NetworkPolicy') -> 'IsAllowed':
    return is_any_address if policy.allow_http or policy.allow_private_network else is_public_address


def _check_url(request: httpx.Request, policy: 'NetworkPolicy') -> None:
    url = str(request.url)
    if not is_safe_url(url, policy.allow_http, policy.allow_private_network):
        origin = f'{request.url.scheme}://{request.url.host}'
        is_allowable = is_safe_url(url, allow_http=True, allow_private_network=True)
        hint = ': the OAuth client needs `allow_http` or `allow_private_network` for it' if is_allowable else ''
        raise httpx.UnsupportedProtocol(f'Refusing to request {origin!r}{hint}', request=request)


class PolicyTransport(httpx.BaseTransport):
    """Checks the URL and the address of every request, redirects included.

    Args:
        policy: What may be connected to.
        client_kwargs: Arguments of the ``httpx`` client that the transport is for.
    """

    def __init__(self, policy: 'NetworkPolicy', client_kwargs: t.Mapping[str, t.Any]) -> None:
        self._policy = policy
        self._transport = GuardedTransport(_get_address_check(policy), **_get_transport_options(client_kwargs))

    @te.override
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        _check_url(request, self._policy)
        with _convert_errors(request):
            response = self._transport.handle_request(request)

        response.stream = _Stream(t.cast('httpx.SyncByteStream', response.stream), request)
        return response

    @te.override
    def close(self) -> None:
        self._transport.close()


class AsyncPolicyTransport(httpx.AsyncBaseTransport):
    """Asynchronous counterpart of :class:`PolicyTransport`."""

    def __init__(self, policy: 'NetworkPolicy', client_kwargs: t.Mapping[str, t.Any]) -> None:
        self._policy = policy
        self._transport = AsyncGuardedTransport(_get_address_check(policy), **_get_transport_options(client_kwargs))

    @te.override
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        _check_url(request, self._policy)
        with _convert_errors(request):
            response = await self._transport.handle_async_request(request)

        response.stream = _AsyncStream(t.cast('httpx.AsyncByteStream', response.stream), request)
        return response

    @te.override
    async def aclose(self) -> None:
        await self._transport.aclose()
