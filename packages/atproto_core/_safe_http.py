"""Requests to URLs chosen by third parties."""

import ipaddress
import json
import re
import socket
import ssl
import time
import typing as t
from dataclasses import dataclass
from urllib.parse import urlsplit

import anyio
import httpcore
import httpx

from atproto_core._encodings import get_compressions
from atproto_core._guarded_transport import (
    AsyncGuardedTransport,
    ForbiddenAddressError,
    GuardedTransport,
    IsAllowed,
    get_time_left,
    is_any_address,
    use_deadline,
)
from atproto_core.exceptions import AtProtocolError

DEFAULT_TIMEOUT: t.Final = 10.0
MAX_RESPONSE_SIZE: t.Final = 1024 * 1024

_BLOCKED_HOSTNAMES: t.Final = frozenset({'localhost', 'metadata.google.internal'})
_BLOCKED_SUFFIXES: t.Final = (
    '.localhost',
    '.localdomain',
    '.local',
    '.internal',
    '.intranet',
    '.private',
    '.lan',
    '.home',
    '.corp',
    '.svc',
    '.home.arpa',
)
# decompression turns a small response into any number of bytes before the size can be checked
_REQUEST_HEADERS: t.Final = {'Accept-Encoding': 'identity'}
_DEFAULT_PORTS: t.Final = {'https': 443, 'http': 80}

_HOSTNAME: t.Final = re.compile(r'[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*')
# every label is a number, which the system resolver reads as an IPv4 address in decimal, octal or hexadecimal
_NUMERIC_HOSTNAME: t.Final = re.compile(r'(0x[0-9a-f]*|[0-9]+)(\.(0x[0-9a-f]*|[0-9]+))*')
_NAT64_NETWORK: t.Final = ipaddress.ip_network('64:ff9b::/96')
_IPV4_COMPATIBLE_NETWORK: t.Final = ipaddress.ip_network('::/96')
_IPV4_TRANSLATED_NETWORK: t.Final = ipaddress.ip_network('::ffff:0:0:0/96')
_IPV4_EMBEDDING_NETWORKS: t.Final = (_NAT64_NETWORK, _IPV4_COMPATIBLE_NETWORK, _IPV4_TRANSLATED_NETWORK)

_REQUEST_ERRORS: t.Final = (
    httpx.HTTPError,
    httpx.InvalidURL,
    httpcore.NetworkError,
    httpcore.ProtocolError,
    httpcore.ProxyError,
    httpcore.TimeoutException,
    httpcore.UnsupportedProtocol,
    ssl.SSLError,
    # httpx lets it escape when a redirect has a malformed URL
    ValueError,
)

_IpAddress = t.Union[ipaddress.IPv4Address, ipaddress.IPv6Address]


class HttpRequestError(AtProtocolError):
    """A request could not be completed."""


class ResponseTooLargeError(HttpRequestError):
    """The host works, but its response is over the size limit."""


class UnsafeUrlError(HttpRequestError, ValueError):
    """A URL was rejected by the request policy."""


def _parse_ip(hostname: str) -> t.Optional[_IpAddress]:
    try:
        return ipaddress.ip_address(hostname)
    except ValueError:
        pass

    if not _NUMERIC_HOSTNAME.fullmatch(hostname):
        return None

    try:
        return ipaddress.IPv4Address(socket.inet_aton(hostname))
    except OSError:
        return None


def _unwrap_ipv6(ip: _IpAddress) -> _IpAddress:
    if isinstance(ip, ipaddress.IPv4Address):
        return ip

    if ip.is_loopback or ip.is_unspecified:
        return ip

    if any(ip in network for network in _IPV4_EMBEDDING_NETWORKS):
        return ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)

    return ip.ipv4_mapped or ip.sixtofour or ip


def _is_public_ip(ip: _IpAddress) -> bool:
    ip = _unwrap_ipv6(ip)
    is_site_local = isinstance(ip, ipaddress.IPv6Address) and ip.is_site_local
    return ip.is_global and not ip.is_multicast and not is_site_local


def is_public_address(address: str) -> bool:
    ip = _parse_ip(address)
    return ip is not None and _is_public_ip(ip)


def _is_loopback(hostname: str) -> bool:
    if hostname == 'localhost':
        return True

    ip = _parse_ip(hostname)
    return ip is not None and _unwrap_ipv6(ip).is_loopback


def _is_public(hostname: str, allow_single_label: bool) -> bool:
    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(_BLOCKED_SUFFIXES):
        return False

    ip = _parse_ip(hostname)
    if ip is None:
        # a numeric last label is an address the resolver understands and this function could not parse
        last_label = hostname.rsplit('.', 1)[-1]
        if last_label.isdigit() or last_label.startswith('0x'):
            return False

        # a name without a dot is resolved through the search domains of the local network
        return (allow_single_label or '.' in hostname) and bool(_HOSTNAME.fullmatch(hostname))

    return _is_public_ip(ip)


def is_safe_url(url: str, allow_http: bool = False, allow_private_network: bool = False) -> bool:
    """Tell whether a third-party URL may be requested.

    Only HTTPS URLs of public hosts pass. IP addresses are recognized in the notations
    the system resolver accepts, including hexadecimal, octal and IPv4 embedded in IPv6.

    Warning:
        Only the URL is inspected. The clients of this module also check the address they connect to.

    Args:
        url: URL to check.
        allow_http: Also allow the ``http`` scheme, loopback hosts and names without a dot.
            For development environments.
        allow_private_network: Also allow private hosts and addresses.
    """
    try:
        parts = urlsplit(url)
        hostname = parts.hostname
        _ = parts.port
    except ValueError:
        return False

    if not hostname or parts.username is not None or parts.password is not None:
        return False

    if parts.scheme not in {'https', 'http'}:
        return False

    if parts.scheme == 'http' and not allow_http:
        return False

    hostname = hostname.lower().rstrip('.')
    if allow_http and _is_loopback(hostname):
        return True

    if allow_private_network:
        return _parse_ip(hostname) is not None or bool(_HOSTNAME.fullmatch(hostname))

    return _is_public(hostname, allow_http)


def get_origin(url: str) -> str:
    """Return the origin of a URL without the default port.

    Raises:
        :class:`ValueError`: The URL has no scheme or host.
    """
    parts = urlsplit(url)
    if not parts.scheme or not parts.hostname:
        raise ValueError(f'Not an absolute URL: {url!r}')

    hostname = parts.hostname.lower()
    if ':' in hostname:
        hostname = f'[{hostname}]'

    if parts.port is None or parts.port == _DEFAULT_PORTS.get(parts.scheme):
        return f'{parts.scheme}://{hostname}'

    return f'{parts.scheme}://{hostname}:{parts.port}'


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    headers: httpx.Headers
    content: bytes

    def json(self) -> t.Any:
        """Decode the body as JSON, or return :obj:`None` when it is not JSON."""
        try:
            return json.loads(self.content)
        except (ValueError, RecursionError):
            return None

    @property
    def is_success(self) -> bool:
        return 200 <= self.status_code < 300

    @property
    def is_json(self) -> bool:
        content_type: str = self.headers.get('content-type', '')
        return content_type.split(';', 1)[0].strip().lower() == 'application/json'


class _HttpClientBase:
    request_error: t.ClassVar[t.Type[Exception]] = HttpRequestError
    response_too_large_error: t.ClassVar[t.Type[Exception]] = ResponseTooLargeError
    unsafe_url_error: t.ClassVar[t.Type[Exception]] = UnsafeUrlError

    def __init__(self, allow_http: bool, allow_private_network: bool, timeout: float, max_response_size: int) -> None:
        self._allow_http = allow_http
        self._allow_private_network = allow_private_network
        self._timeout = timeout
        self._max_response_size = max_response_size

    @property
    def _is_allowed_address(self) -> IsAllowed:
        return is_any_address if self._allow_http or self._allow_private_network else is_public_address

    def _start(self, url: str) -> float:
        """Check the URL and return the deadline of the request."""
        if not is_safe_url(url, self._allow_http, self._allow_private_network):
            raise self.unsafe_url_error(f'Refusing to request {url!r}')

        return time.monotonic() + get_time_left(self._timeout)

    def _ensure_not_compressed(self, url: str, response: httpx.Response) -> None:
        if get_compressions(response.headers):
            raise self.request_error(f'Response of {url!r} is compressed, which was not requested')

    def _ensure_within_limits(self, url: str, size: int, deadline: float) -> None:
        if size > self._max_response_size:
            raise self.response_too_large_error(f'Response of {url!r} is larger than {self._max_response_size} bytes')

        # the timeout of httpx restarts with every chunk, which lets a server hold a connection open indefinitely
        if time.monotonic() > deadline:
            raise self.request_error(f'Response of {url!r} took too long')


class HttpClient(_HttpClientBase):
    """HTTP client for requests to third-party URLs. Redirects are not followed.

    A host is refused if it has no public address, and the connection goes to the address that was checked.
    A proxy from the environment connects to hosts itself, so then only the URL is checked.

    Args:
        transport: Transport to use instead of the one that checks addresses.
        allow_http: See :func:`is_safe_url`. Addresses are not checked.
        timeout: Seconds for the whole request, the response body included. The system can not be interrupted while it
            looks up a name, so a synchronous request may take longer by that time.
        allow_private_network: See :func:`is_safe_url`. Addresses are not checked.
        max_response_size: Number of bytes after which a response is refused.
    """

    def __init__(
        self,
        transport: t.Optional[httpx.BaseTransport] = None,
        allow_http: bool = False,
        timeout: float = DEFAULT_TIMEOUT,
        *,
        allow_private_network: bool = False,
        max_response_size: int = MAX_RESPONSE_SIZE,
    ) -> None:
        super().__init__(allow_http, allow_private_network, timeout, max_response_size)
        self._client = httpx.Client(
            transport=GuardedTransport(self._is_allowed_address) if transport is None else transport,
            headers=_REQUEST_HEADERS,
            timeout=timeout,
            follow_redirects=False,
        )

    def request(self, method: str, url: str, **kwargs: t.Any) -> HttpResponse:
        deadline = self._start(url)

        try:
            with use_deadline(deadline), self._client.stream(method, url, **kwargs) as response:
                self._ensure_not_compressed(url, response)
                chunks: t.List[bytes] = []
                size = 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    self._ensure_within_limits(url, size, deadline)
                    chunks.append(chunk)

                return HttpResponse(response.status_code, response.headers, b''.join(chunks))
        except ForbiddenAddressError as e:
            raise self.unsafe_url_error(f'Refusing to request {url!r}: {e}') from e
        except _REQUEST_ERRORS as e:
            raise self.request_error(f'Request to {url!r} failed: {e!r}') from e

    def close(self) -> None:
        self._client.close()


class AsyncHttpClient(_HttpClientBase):
    """Asynchronous counterpart of :class:`HttpClient`."""

    def __init__(
        self,
        transport: t.Optional[httpx.AsyncBaseTransport] = None,
        allow_http: bool = False,
        timeout: float = DEFAULT_TIMEOUT,
        *,
        allow_private_network: bool = False,
        max_response_size: int = MAX_RESPONSE_SIZE,
    ) -> None:
        super().__init__(allow_http, allow_private_network, timeout, max_response_size)
        self._client = httpx.AsyncClient(
            transport=AsyncGuardedTransport(self._is_allowed_address) if transport is None else transport,
            headers=_REQUEST_HEADERS,
            timeout=timeout,
            follow_redirects=False,
        )

    async def request(self, method: str, url: str, **kwargs: t.Any) -> HttpResponse:
        deadline = self._start(url)

        try:
            with anyio.fail_after(max(deadline - time.monotonic(), 0)):
                return await self._send(method, url, deadline, **kwargs)
        except TimeoutError as e:
            raise self.request_error(f'Response of {url!r} took too long') from e
        except ForbiddenAddressError as e:
            raise self.unsafe_url_error(f'Refusing to request {url!r}: {e}') from e
        except _REQUEST_ERRORS as e:
            raise self.request_error(f'Request to {url!r} failed: {e!r}') from e

    async def _send(self, method: str, url: str, deadline: float, **kwargs: t.Any) -> HttpResponse:
        async with self._client.stream(method, url, **kwargs) as response:
            self._ensure_not_compressed(url, response)
            chunks: t.List[bytes] = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                self._ensure_within_limits(url, size, deadline)
                chunks.append(chunk)

            return HttpResponse(response.status_code, response.headers, b''.join(chunks))

    async def close(self) -> None:
        await self._client.aclose()
