"""HTTP transports that choose the addresses they connect to."""

import asyncio
import functools
import os
import socket
import time
import typing as t
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar

import anyio
import httpcore
import httpx
import typing_extensions as te

if t.TYPE_CHECKING:
    import ssl

MAX_CONNECTIONS: t.Final = 100
_MAX_KEEPALIVE_CONNECTIONS: t.Final = 20
_KEEPALIVE_EXPIRY: t.Final = 5.0
DEFAULT_LIMITS: t.Final = httpx.Limits(
    max_connections=MAX_CONNECTIONS,
    max_keepalive_connections=_MAX_KEEPALIVE_CONNECTIONS,
    keepalive_expiry=_KEEPALIVE_EXPIRY,
)
_HTTP_SCHEMES: t.Final = frozenset({'http', 'https'})
_PROXY_SCHEMES: t.Final = ('http', 'https', 'all')
_MAX_LOOKUPS: t.Final = 16

IsAllowed: te.TypeAlias = t.Callable[[str], bool]
SocketOptions: te.TypeAlias = t.Optional[t.Iterable[httpcore.SOCKET_OPTION]]

T = t.TypeVar('T')

_deadline: ContextVar[t.Optional[float]] = ContextVar('_deadline', default=None)


class ForbiddenAddressError(Exception):
    """A host has only addresses that must not be connected to."""


@contextmanager
def use_deadline(deadline: float) -> t.Generator[None, None, None]:
    """Limit all requests in this context by one moment of ``time.monotonic``. An earlier limit stays in force."""
    outer = _deadline.get()
    token = _deadline.set(deadline if outer is None else min(deadline, outer))
    try:
        yield
    finally:
        _deadline.reset(token)


def get_time_left(timeout: float) -> float:
    """Get a timeout that does not outlast the limit of :func:`use_deadline`."""
    deadline = _deadline.get()
    return timeout if deadline is None else max(min(timeout, deadline - time.monotonic()), 0)


def _limit_timeout(timeout: t.Optional[float], error: t.Type[httpcore.TimeoutException]) -> t.Optional[float]:
    deadline = _deadline.get()
    if deadline is None:
        return timeout

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise error('The request took too long')

    return remaining if timeout is None else min(timeout, remaining)


def _filter_addresses(host: str, found: t.Iterable[t.Tuple[t.Any, ...]], is_allowed: IsAllowed) -> t.List[str]:
    addresses = dict.fromkeys(str(info[4][0]) for info in found)
    allowed = [address for address in addresses if is_allowed(address)]
    if not allowed:
        raise ForbiddenAddressError(f'{host} has no address that may be connected to')

    return allowed


class _TimeShare:
    """Divides a timeout between attempts, so that one dead address does not use up all of it."""

    def __init__(self, timeout: t.Optional[float], attempts: int) -> None:
        self._deadline = None if timeout is None else time.monotonic() + timeout
        self._attempts = attempts

    def take(self) -> t.Optional[float]:
        attempts = self._attempts
        self._attempts -= 1
        if self._deadline is None:
            return None

        return max(self._deadline - time.monotonic(), 0.001) / attempts


class _DeadlineStream(httpcore.NetworkStream):
    def __init__(self, stream: httpcore.NetworkStream) -> None:
        self._stream = stream

    @te.override
    def read(self, max_bytes: int, timeout: t.Optional[float] = None) -> bytes:
        return self._stream.read(max_bytes, _limit_timeout(timeout, httpcore.ReadTimeout))

    @te.override
    def write(self, buffer: bytes, timeout: t.Optional[float] = None) -> None:
        self._stream.write(buffer, _limit_timeout(timeout, httpcore.WriteTimeout))

    @te.override
    def close(self) -> None:
        self._stream.close()

    @te.override
    def start_tls(
        self,
        ssl_context: 'ssl.SSLContext',
        server_hostname: t.Optional[str] = None,
        timeout: t.Optional[float] = None,
    ) -> httpcore.NetworkStream:
        timeout = _limit_timeout(timeout, httpcore.ConnectTimeout)
        return _DeadlineStream(self._stream.start_tls(ssl_context, server_hostname, timeout))

    @te.override
    def get_extra_info(self, info: str) -> t.Any:
        return self._stream.get_extra_info(info)


class _Backend(httpcore.NetworkBackend):
    def __init__(self, is_allowed: IsAllowed) -> None:
        self._is_allowed = is_allowed
        self._backend = httpcore.SyncBackend()

    @te.override
    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: t.Optional[float] = None,
        local_address: t.Optional[str] = None,
        socket_options: SocketOptions = None,
    ) -> httpcore.NetworkStream:
        try:
            found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as e:
            raise httpcore.ConnectError(str(e)) from e

        addresses = _filter_addresses(host, found, self._is_allowed)
        time_share = _TimeShare(_limit_timeout(timeout, httpcore.ConnectTimeout), len(addresses))
        error: t.Optional[Exception] = None
        for address in addresses:
            try:
                stream = self._backend.connect_tcp(address, port, time_share.take(), local_address, socket_options)
                return _DeadlineStream(stream)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as e:
                error = e

        raise error or httpcore.ConnectError(host)


@functools.cache
def _get_lookup_threads() -> ThreadPoolExecutor:
    """Get threads only for lookups: they can not be cancelled, so slow ones would use up those of the event loop."""
    return ThreadPoolExecutor(_MAX_LOOKUPS, thread_name_prefix='atproto-dns')


if hasattr(os, 'register_at_fork'):
    os.register_at_fork(after_in_child=_get_lookup_threads.cache_clear)


class _AsyncBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, is_allowed: IsAllowed) -> None:
        self._is_allowed = is_allowed
        self._backend = t.cast('httpcore.AsyncNetworkBackend', httpcore.AnyIOBackend())

    async def _look_up(self, host: str, port: int) -> t.Any:
        look_up = functools.partial(socket.getaddrinfo, host, port, type=socket.SOCK_STREAM)
        return await asyncio.get_running_loop().run_in_executor(_get_lookup_threads(), look_up)

    @te.override
    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: t.Optional[float] = None,
        local_address: t.Optional[str] = None,
        socket_options: SocketOptions = None,
    ) -> httpcore.AsyncNetworkStream:
        started_at = time.monotonic()
        try:
            with anyio.fail_after(timeout):
                found = await self._look_up(host, port)
        except TimeoutError as e:
            raise httpcore.ConnectTimeout(f'Looking up {host} took too long') from e
        except OSError as e:
            raise httpcore.ConnectError(str(e)) from e

        addresses = _filter_addresses(host, found, self._is_allowed)
        time_left = None if timeout is None else timeout - (time.monotonic() - started_at)
        time_share = _TimeShare(time_left, len(addresses))
        error: t.Optional[Exception] = None
        for address in addresses:
            try:
                return await self._backend.connect_tcp(address, port, time_share.take(), local_address, socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as e:
                error = e

        raise error or httpcore.ConnectError(host)


class _Stream(httpx.SyncByteStream):
    def __init__(self, response: httpcore.Response) -> None:
        self._response = response

    @te.override
    def __iter__(self) -> t.Iterator[bytes]:
        return self._response.iter_stream()

    @te.override
    def close(self) -> None:
        self._response.close()


class _AsyncStream(httpx.AsyncByteStream):
    def __init__(self, response: httpcore.Response) -> None:
        self._response = response

    @te.override
    def __aiter__(self) -> t.AsyncIterator[bytes]:
        return self._response.aiter_stream()

    @te.override
    async def aclose(self) -> None:
        await self._response.aclose()


def _get_proxies(trust_env: bool) -> t.Dict[str, str]:
    proxies = urllib.request.getproxies() if trust_env else {}
    return {
        scheme: proxies[scheme] if '://' in proxies[scheme] else f'http://{proxies[scheme]}'
        for scheme in _PROXY_SCHEMES
        if proxies.get(scheme)
    }


def _create_pool_options(
    ssl_context: t.Optional['ssl.SSLContext'], limits: httpx.Limits, http1: bool, http2: bool
) -> t.Dict[str, t.Any]:
    return {
        'ssl_context': ssl_context or httpx.create_ssl_context(),
        'max_connections': limits.max_connections,
        'max_keepalive_connections': limits.max_keepalive_connections,
        'keepalive_expiry': limits.keepalive_expiry,
        'http1': http1,
        'http2': http2,
    }


def _create_proxy_options(proxy: httpx.Proxy, pool_options: t.Mapping[str, t.Any]) -> t.Dict[str, t.Any]:
    options = dict(pool_options)
    options.update(proxy_url=str(proxy.url), proxy_auth=proxy.raw_auth)
    if proxy.url.scheme in _HTTP_SCHEMES:
        options['proxy_headers'] = proxy.headers.raw

    return options


def is_any_address(_: str) -> bool:
    """Allow every address, as :data:`IsAllowed` of a transport."""
    return True


def _create_proxy_pool(url: str, pool_options: t.Mapping[str, t.Any]) -> httpcore.ConnectionPool:
    proxy = httpx.Proxy(url)
    options = _create_proxy_options(proxy, pool_options)
    options['network_backend'] = _Backend(is_any_address)
    if proxy.url.scheme in _HTTP_SCHEMES:
        return httpcore.HTTPProxy(**options)

    return t.cast('httpcore.ConnectionPool', httpcore.SOCKSProxy(**options))


def _create_async_proxy_pool(url: str, pool_options: t.Mapping[str, t.Any]) -> httpcore.AsyncConnectionPool:
    proxy = httpx.Proxy(url)
    options = _create_proxy_options(proxy, pool_options)
    options['network_backend'] = _AsyncBackend(is_any_address)
    if proxy.url.scheme in _HTTP_SCHEMES:
        return httpcore.AsyncHTTPProxy(**options)

    return t.cast('httpcore.AsyncConnectionPool', httpcore.AsyncSOCKSProxy(**options))


def _find_proxy(proxies: t.Mapping[str, T], url: httpx.URL) -> t.Optional[T]:
    proxy = proxies.get(url.scheme) or proxies.get('all')
    if proxy is None or urllib.request.proxy_bypass(url.host):
        return None

    return proxy


def _convert_request(request: httpx.Request) -> httpcore.Request:
    url = httpcore.URL(
        scheme=request.url.raw_scheme,
        host=request.url.raw_host,
        port=request.url.port,
        target=request.url.raw_path,
    )
    return httpcore.Request(
        request.method, url, headers=request.headers.raw, content=request.stream, extensions=request.extensions
    )


class GuardedTransport(httpx.BaseTransport):
    """Connects only to allowed addresses. The address that is checked is the one that is used.

    A proxy from the environment is used as ``httpx`` does. It resolves the names itself, so nothing is checked then.

    Args:
        is_allowed: Tells whether an IP address may be connected to.
        ssl_context: TLS configuration. The one of ``httpx`` by default.
        limits: Limits of the connection pool.
        http1: Use HTTP/1.1.
        http2: Use HTTP/2.
        trust_env: Use a proxy from the environment.
    """

    def __init__(
        self,
        is_allowed: IsAllowed,
        *,
        ssl_context: t.Optional['ssl.SSLContext'] = None,
        limits: httpx.Limits = DEFAULT_LIMITS,
        http1: bool = True,
        http2: bool = False,
        trust_env: bool = True,
    ) -> None:
        options = _create_pool_options(ssl_context, limits, http1, http2)
        self._proxies = {scheme: _create_proxy_pool(url, options) for scheme, url in _get_proxies(trust_env).items()}
        self._pool = httpcore.ConnectionPool(**options, network_backend=_Backend(is_allowed))

    @te.override
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        pool = _find_proxy(self._proxies, request.url) or self._pool
        response = pool.handle_request(_convert_request(request))
        return httpx.Response(
            response.status, headers=response.headers, stream=_Stream(response), extensions=response.extensions
        )

    @te.override
    def close(self) -> None:
        self._pool.close()
        for proxy in self._proxies.values():
            proxy.close()


class AsyncGuardedTransport(httpx.AsyncBaseTransport):
    """Asynchronous counterpart of :class:`GuardedTransport`."""

    def __init__(
        self,
        is_allowed: IsAllowed,
        *,
        ssl_context: t.Optional['ssl.SSLContext'] = None,
        limits: httpx.Limits = DEFAULT_LIMITS,
        http1: bool = True,
        http2: bool = False,
        trust_env: bool = True,
    ) -> None:
        options = _create_pool_options(ssl_context, limits, http1, http2)
        self._proxies = {
            scheme: _create_async_proxy_pool(url, options) for scheme, url in _get_proxies(trust_env).items()
        }
        self._pool = httpcore.AsyncConnectionPool(**options, network_backend=_AsyncBackend(is_allowed))

    @te.override
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        pool = _find_proxy(self._proxies, request.url) or self._pool
        response = await pool.handle_async_request(_convert_request(request))
        return httpx.Response(
            response.status, headers=response.headers, stream=_AsyncStream(response), extensions=response.extensions
        )

    @te.override
    async def aclose(self) -> None:
        await self._pool.aclose()
        for proxy in self._proxies.values():
            await proxy.aclose()
