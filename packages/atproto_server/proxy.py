"""Forwarding of calls to other services that the ``atproto-proxy`` header names."""

import asyncio
import itertools
import json
import re
import threading
import time
import typing as t
import zlib
from dataclasses import dataclass, field

import anyio
import httpx
import typing_extensions as te
from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core._guarded_transport import (
    MAX_CONNECTIONS,
    AsyncGuardedTransport,
    ForbiddenAddressError,
    GuardedTransport,
    is_any_address,
    use_deadline,
)
from atproto_core._safe_http import _REQUEST_ERRORS, get_origin, is_public_address, is_safe_url
from atproto_core.nsid import validate_nsid
from atproto_core.uri.space import is_did
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache
from atproto_identity.did.resolver import AsyncDidResolver, DidResolver
from atproto_lexicon.method import Procedure, Query

from atproto_server._calls import call_application
from atproto_server._nsids import NsidPatterns
from atproto_server.auth._issuers import Issuers
from atproto_server.auth.base import AnyAuth, AsyncAuth, Auth
from atproto_server.auth.session import create_service_jwt
from atproto_server.exceptions import (
    AuthRequiredError,
    ForbiddenError,
    InvalidRequestError,
    RateLimitedError,
    UpstreamError,
    XrpcServerError,
)
from atproto_server.http import CONTENT_TYPE_BINARY, AsyncBodyStream, BodyStream, Headers, Reply
from atproto_server.middleware._base import add_vary
from atproto_server.params import ParamsParser
from atproto_server.routing import PROXY_HEADER, Handler, Method, Route, normalize_nsid

if t.TYPE_CHECKING:
    from atproto_core.did_doc import DidDocument
    from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

    from atproto_server.context import Context
    from atproto_server.http import XrpcRequest

CredentialsT = t.TypeVar('CredentialsT')

_DEFAULT_TIMEOUT: t.Final = 30.0
_DEFAULT_MAX_DURATION: t.Final = 300.0
_DEFAULT_MAX_RESPONSE_SIZE: t.Final = 50 * 1024 * 1024
_MAX_ERROR_SIZE: t.Final = 64 * 1024
_DEFAULT_MAX_CALLS_PER_SERVICE: t.Final = 10
# half of the connections of a transport, so that callers cannot take those of the services that rules name
_MAX_CALLS_BY_WILDCARD: t.Final = MAX_CONNECTIONS // 2
_LOOKUPS_PER_MINUTE: t.Final = 3000
_REFETCHES_PER_MINUTE: t.Final = 600

_ANY: t.Final = '*'
_ANY_ENCODING: t.Final = '*/*'
_SERVICE_ID_REGEX: t.Final = re.compile(r'[A-Za-z0-9._-]+')

# these manage the account of the caller, so another service must never get a token for them
_PROTECTED_METHODS: t.Final = NsidPatterns(
    [
        'com.atproto.server.*',
        'com.atproto.admin.sendEmail',
        'com.atproto.identity.requestPlcOperationSignature',
        'com.atproto.identity.signPlcOperation',
        'com.atproto.identity.submitPlcOperation',
        'com.atproto.identity.updateHandle',
    ]
)

_REQUEST_HEADERS: t.Final = ('accept-language', 'atproto-accept-labelers', 'x-bsky-topics')
_REQUEST_BODY_HEADERS: t.Final = ('content-type', 'content-length')
_REQUEST_HEADER_PREFIX: t.Final = 'x-atproto-'
_RESPONSE_BODY_HEADERS: t.Final = ('content-length', 'content-encoding', 'content-language', 'vary')
_RESPONSE_HEADERS: t.Final = ('atproto-repo-rev', 'atproto-content-labelers', 'retry-after')

_ZLIB_ENCODINGS: t.Final = frozenset({'gzip', 'x-gzip', 'deflate'})
_ANY_ZLIB_FORMAT: t.Final = zlib.MAX_WBITS | 32

# a page of another service must not run as a page of this one
_SAFETY_HEADERS: t.Final = {
    'content-security-policy': "default-src 'none'; sandbox",
    'x-content-type-options': 'nosniff',
}

_FORWARDING_ERRORS: t.Final = (*_REQUEST_ERRORS, ForbiddenAddressError, TimeoutError, asyncio.TimeoutError)


@dataclass(frozen=True)
class ProxyRule:
    """Calls that a proxy forwards.

    Attributes:
        service: Service that may be called, such as ``did:web:api.bsky.app#bsky_appview``. ``*#bsky_fg`` means
            this service of any DID, and ``*`` any service.
        methods: Methods that may be called: NSIDs, namespaces such as ``app.bsky.*``, or ``*``.
        url: URL of the service instead of the one in its DID document. It may be in a private network.
        full_audience: Whether tokens name the DID together with the service ID. Bluesky services expect the DID only.

    Raises:
        :class:`ValueError`: An attribute is malformed.
    """

    service: str
    methods: t.Collection[str]
    url: t.Optional[str] = None
    full_audience: bool = False

    def __post_init__(self) -> None:
        did, _, service_id = self.service.partition('#')
        is_service = (did == _ANY or is_did(did)) and _SERVICE_ID_REGEX.fullmatch(service_id)
        if self.service != _ANY and not is_service:
            raise ValueError(f'{self.service!r} is not a service such as "did:web:example.com#my_app"')
        if self.url is not None and (did == _ANY or not _is_origin(self.url)):
            raise ValueError('`url` must be an HTTP URL without a path and a default port, for a service with a DID')

        NsidPatterns(self.methods)


def _is_origin(url: str) -> bool:
    try:
        return url.startswith(('http://', 'https://')) and get_origin(url) == url.rstrip('/').lower()
    except ValueError:
        return False


@dataclass(frozen=True)
class ProxySigner:
    """Issuer of the tokens for forwarded calls.

    Attributes:
        did: DID that makes the calls.
        private_key: P-256 or secp256k1 key. The DID document of the issuer has its public key.
        key_id: ID of the key in the DID document. The receiver assumes ``#atproto`` without it.
    """

    did: str
    private_key: 'EllipticCurvePrivateKey' = field(repr=False)
    key_id: t.Optional[str] = None


SignerCallback: te.TypeAlias = t.Callable[[CredentialsT], t.Optional[ProxySigner]]
AsyncSignerCallback: te.TypeAlias = t.Callable[
    [CredentialsT], t.Union[t.Optional[ProxySigner], t.Awaitable[t.Optional[ProxySigner]]]
]


@dataclass(frozen=True)
class _Target:
    did: str
    service_id: str
    rule: ProxyRule

    @property
    def name(self) -> str:
        return f'{self.did}#{self.service_id}'

    @property
    def is_named(self) -> bool:
        """Whether the operator chose the service, and not the caller."""
        return self.rule.service == self.name

    @property
    def audience(self) -> str:
        return self.name if self.rule.full_audience else self.did


class ProxyBase:
    """What both proxies share: decisions, headers and errors."""

    #: Kind of the server that the proxy belongs to.
    is_async: t.ClassVar[bool]

    def __init__(
        self,
        allow: t.Sequence[ProxyRule],
        auth: AnyAuth[t.Any],
        signer: t.Union[ProxySigner, t.Callable[[t.Any], t.Any]],
        issuers: Issuers,
        timeout: float,
        max_duration: float,
        max_response_size: int,
        max_calls_per_service: int,
    ) -> None:
        if not allow:
            raise ValueError('`allow` must name what may be forwarded')
        if not 1 <= max_calls_per_service <= _MAX_CALLS_BY_WILDCARD:
            raise ValueError(f'`max_calls_per_service` must be from 1 to {_MAX_CALLS_BY_WILDCARD}')

        self.auth = auth
        self._rules = [(rule, NsidPatterns(rule.methods)) for rule in allow]
        self._has_urls = any(rule.url is not None for rule in allow)
        self._signer = signer
        self._services = issuers
        self._timeouts = httpx.Timeout(timeout).as_dict()
        self._max_duration = max_duration
        self._max_response_size = max_response_size
        self._calls = _RunningCalls(max_calls_per_service, _MAX_CALLS_BY_WILDCARD)

    def create_route(self, service: str, request: 'XrpcRequest') -> Route:
        """Get the route that forwards a request.

        Args:
            service: Value of the ``atproto-proxy`` header.
            request: Request of a method that this server does not have.

        Raises:
            :class:`InvalidRequestError`: The header or the method is malformed.
            :class:`ForbiddenError`: Such calls are not forwarded.
        """
        if not validate_nsid(request.nsid, soft_fail=True):
            raise InvalidRequestError('Invalid NSID in the path')

        nsid = normalize_nsid(request.nsid)
        target = self._get_target(service, nsid)
        method: Method = Query(nsid, output_ref=bytes, output_encoding=_ANY_ENCODING)
        if request.method == 'POST':
            method = Procedure(
                nsid,
                input_ref=bytes,
                input_encoding=_ANY_ENCODING,
                output_ref=bytes,
                output_encoding=_ANY_ENCODING,
            )

        return Route(
            method=method,
            handler=self._create_handler(target, has_body=request.method == 'POST'),
            is_async=self.is_async,
            auth=self.auth,
            params=ParamsParser(None),
            is_streamed=request.method == 'POST',
        )

    def _create_handler(self, target: _Target, has_body: bool) -> Handler:
        raise NotImplementedError

    def _open_upload(self, body: t.Any, first_chunk: bytes = b'') -> t.Any:
        raise NotImplementedError

    def _send(self, request: httpx.Request, is_private: bool, deadline: float) -> t.Any:
        raise NotImplementedError

    def _open_download(self, response: httpx.Response, limits: '_Limits', on_close: t.Callable[[], None]) -> t.Any:
        raise NotImplementedError

    def _get_target(self, service: str, nsid: str) -> _Target:
        did, _, service_id = service.partition('#')
        if not is_did(did) or not _SERVICE_ID_REGEX.fullmatch(service_id):
            raise InvalidRequestError(f'The {PROXY_HEADER} header must be a DID with a service ID')
        if nsid in _PROTECTED_METHODS:
            raise ForbiddenError(f'{nsid} is never forwarded')

        names = (service, f'{_ANY}#{service_id}', _ANY)
        for rule, methods in self._rules:
            if rule.service in names and nsid in methods:
                return _Target(did, service_id, rule)

        raise ForbiddenError(f'This server does not forward {nsid} to {service}')

    def _forward_flow(self, target: _Target, ctx: 'Context[t.Any]', body: t.Any) -> Flow[Reply[t.Any]]:
        deadline = time.monotonic() + self._max_duration
        request = yield from self._prepare_flow(target, ctx, body)
        leave = _do_nothing if target.is_named else self._calls.enter(target.did)
        try:
            response: httpx.Response = yield call(self._send, request, target.rule.url is not None, deadline)
        except BaseException as e:
            leave()
            if isinstance(e, _FORWARDING_ERRORS):
                raise UpstreamError(f'{target.name} is unreachable: {e!r}') from e
            raise

        is_error = 400 <= response.status_code < 500
        max_size = _MAX_ERROR_SIZE if is_error else self._max_response_size
        download = self._open_download(response, _Limits(max_size, deadline), leave)
        try:
            _check_response(target, response, max_size)
            if is_error:
                raise _build_error(response, (yield call(download.read)))
        except BaseException:
            yield call(download.close)
            raise

        content_type = response.headers.get('content-type', '')
        headers = Headers({**_select_response_headers(response, _RESPONSE_BODY_HEADERS), **_SAFETY_HEADERS})
        add_vary(headers, _get_forwarded_names(ctx.request.headers))
        return Reply(
            download,
            headers=headers,
            encoding=content_type if '/' in content_type and _is_plain_text(content_type) else CONTENT_TYPE_BINARY,
        )

    def _prepare_flow(self, target: _Target, ctx: 'Context[t.Any]', body: t.Any) -> Flow[httpx.Request]:
        request = ctx.request
        if not request.query.isascii() or not request.query.isprintable() or ' ' in request.query:
            raise InvalidRequestError('Query string must be percent-encoded')

        signer = yield from self._get_signer_flow(ctx.auth)
        origin = get_origin(target.rule.url) if target.rule.url else (yield from self._get_origin_flow(target))
        headers = _select_request_headers(request.headers, has_body=body is not None)
        if signer is not None:
            token = create_service_jwt(
                iss=signer.did,
                aud=target.audience,
                lxm=ctx.method.nsid,
                private_key=signer.private_key,
                key_id=signer.key_id,
            )
            headers.append(('authorization', f'Bearer {token}'))

        path = f'/xrpc/{ctx.method.nsid}'
        url = httpx.URL(origin).copy_with(raw_path=(f'{path}?{request.query}' if request.query else path).encode())
        raw_headers = [(name.encode('latin-1'), value.encode('latin-1')) for name, value in headers]
        return httpx.Request(
            request.method,
            url,
            headers=raw_headers,
            content=None if body is None else (yield from self._get_content_flow(request.headers, body)),
            extensions={'timeout': self._timeouts},
        )

    def _get_content_flow(self, headers: Headers, body: t.Any) -> Flow[t.Any]:
        if 'content-length' in headers or 'transfer-encoding' in headers:
            return self._open_upload(body)

        # over HTTP/2 there may be a body all the same
        first_chunk: bytes = yield call(body.read_chunk)
        return self._open_upload(body, first_chunk) if first_chunk else b''

    def _get_signer_flow(self, credentials: object) -> Flow[t.Optional[ProxySigner]]:
        if credentials is None:
            return None
        if isinstance(self._signer, ProxySigner):
            return self._signer

        signer: t.Optional[ProxySigner] = yield from call_application(self._signer, credentials)
        return signer

    def _get_origin_flow(self, target: _Target) -> Flow[str]:
        try:
            document = yield from self._services.get_flow(target.did)
        except RateLimitedError as e:
            raise RateLimitedError('Too many unknown services', retry_after=1) from e
        except AuthRequiredError as e:
            raise InvalidRequestError(f'Could not resolve {target.did}') from e

        endpoint = _find_endpoint(document, target)
        if endpoint is None or not is_safe_url(endpoint):
            raise InvalidRequestError(f'The DID document has no usable endpoint of {target.name}')

        return get_origin(endpoint)


def _find_endpoint(document: 'DidDocument', target: _Target) -> t.Optional[str]:
    names = (f'#{target.service_id}', target.name)
    for service in document.service or ():
        if service.id in names:
            return service.service_endpoint if isinstance(service.service_endpoint, str) else None

    return None


def _select_request_headers(headers: Headers, has_body: bool) -> t.List[t.Tuple[str, str]]:
    names = [*_REQUEST_HEADERS, *(_REQUEST_BODY_HEADERS if has_body else ())]
    selected = [(name, headers[name]) for name in names if name in headers and not _is_false_length(name, headers)]
    selected.extend((name, value) for name, value in headers.multi_items() if name.startswith(_REQUEST_HEADER_PREFIX))
    # `httpx` would ask for encodings that the client may not understand
    selected.append(('accept-encoding', headers.get('accept-encoding') or 'identity'))
    return selected


def _get_forwarded_names(headers: Headers) -> t.List[str]:
    """Get the names of the request headers that the answer of a service may depend on."""
    custom = [name for name in headers if name.startswith(_REQUEST_HEADER_PREFIX)]
    return ['accept-encoding', *_REQUEST_HEADERS, *custom]


def _select_response_headers(response: httpx.Response, extra: t.Sequence[str] = ()) -> t.Dict[str, str]:
    names = (*_RESPONSE_HEADERS, *extra)
    return {
        name: response.headers[name]
        for name in names
        if name in response.headers
        and _is_plain_text(response.headers[name])
        and not _is_false_length(name, response.headers, response.status_code)
    }


def _is_false_length(name: str, headers: t.Container[str], status: t.Optional[int] = None) -> bool:
    """Tell whether the header is not the length of the body: a chunked one has another, and a 204 has no body."""
    return name == 'content-length' and ('transfer-encoding' in headers or status == 204)


def _is_plain_text(value: str) -> bool:
    return value.isascii() and value.isprintable()


def _check_response(target: _Target, response: httpx.Response, max_size: int) -> None:
    if not (200 <= response.status_code < 300 or 400 <= response.status_code < 500):
        raise UpstreamError(f'{target.name} answered with status {response.status_code}')

    length = response.headers.get('content-length', '')
    if length.isdigit() and int(length) > max_size:
        raise UpstreamError(f'Response of {target.name} is too large')


def _build_error(response: httpx.Response, content: bytes) -> XrpcServerError:
    try:
        details = json.loads(_decompress(content, response.headers.get('content-encoding', '')))
    except (ValueError, RecursionError, zlib.error):
        details = None

    details = details if isinstance(details, dict) else {}
    name, message = details.get('error'), details.get('message')
    return XrpcServerError(
        message if isinstance(message, str) else 'The service refused the request',
        error=name if isinstance(name, str) else UpstreamError.default_error,
        status=response.status_code,
        headers=_select_response_headers(response),
    )


def _decompress(content: bytes, encoding: str) -> bytes:
    """Decompress the body of an error, up to the limit of its size."""
    if encoding.strip().lower() not in _ZLIB_ENCODINGS:
        return content

    return zlib.decompressobj(_ANY_ZLIB_FORMAT).decompress(content, _MAX_ERROR_SIZE)


def _do_nothing() -> None:
    pass


class _RunningCalls:
    """Number of calls to services that callers chose, so that those that hang do not take all connections."""

    def __init__(self, limit: int, total_limit: int) -> None:
        self._limit = limit
        self._total_limit = total_limit
        self._total = 0
        self._lock = threading.Lock()
        self._counts: t.Dict[str, int] = {}

    def enter(self, did: str) -> t.Callable[[], None]:
        """Count a call.

        Returns:
            Function that ends the call. Another call of it does nothing.

        Raises:
            :class:`RateLimitedError`: The service, or all of them together, have too many calls.
        """
        # the host of a did:web ignores case
        key = did.lower()
        with self._lock:
            count = self._counts.get(key, 0)
            if count >= self._limit or self._total >= self._total_limit:
                raise RateLimitedError('Too many calls to such services at once', retry_after=1)
            self._counts[key] = count + 1
            self._total += 1

        is_running = True

        def leave() -> None:
            nonlocal is_running
            with self._lock:
                if is_running:
                    is_running = False
                    self._leave(key)

        return leave

    def _leave(self, key: str) -> None:
        self._total -= 1
        self._counts[key] -= 1
        if not self._counts[key]:
            del self._counts[key]


class _Limits:
    """Limits of one response."""

    def __init__(self, max_size: int, deadline: float) -> None:
        self._size_left = max_size
        self.deadline = deadline

    def add_chunk(self, chunk: bytes) -> None:
        self._size_left -= len(chunk)
        if self._size_left < 0:
            raise UpstreamError('Response of the service is too large')


def _get_time_left(deadline: float) -> float:
    return max(deadline - time.monotonic(), 0)


class _Download(t.Iterator[bytes]):
    """Response of a service. It must be closed, also when nothing was read."""

    def __init__(self, response: httpx.Response, limits: _Limits, on_close: t.Callable[[], None]) -> None:
        self._response = response
        self._chunks = response.iter_raw()
        self._limits = limits
        self._on_close = on_close

    @te.override
    def __next__(self) -> bytes:
        try:
            with use_deadline(self._limits.deadline):
                chunk = next(self._chunks)
        except _FORWARDING_ERRORS as e:
            raise UpstreamError(f'Response of the service broke off: {e!r}') from e

        self._limits.add_chunk(chunk)
        return chunk

    def read(self) -> bytes:
        return b''.join(self)

    def close(self) -> None:
        try:
            self._response.close()
        finally:
            self._on_close()


class _AsyncDownload(t.AsyncIterator[bytes]):
    """Asynchronous counterpart of :class:`_Download`."""

    def __init__(self, response: httpx.Response, limits: _Limits, on_close: t.Callable[[], None]) -> None:
        self._response = response
        self._chunks = response.aiter_raw()
        self._limits = limits
        self._on_close = on_close
        self._is_reading = False
        self._is_expired = False
        self._expiration: t.Optional[asyncio.Task[None]] = None
        self._timer = asyncio.get_running_loop().call_later(_get_time_left(limits.deadline), self._expire)

    def _expire(self) -> None:
        """Free the connection even if the caller has stopped reading."""
        self._is_expired = True
        if not self._is_reading:
            self._expiration = asyncio.ensure_future(self.close())

    def _check_expiration(self) -> None:
        if self._is_expired:
            raise UpstreamError('Response of the service took too long')

    @te.override
    async def __anext__(self) -> bytes:
        self._check_expiration()
        self._is_reading = True
        try:
            with anyio.fail_after(_get_time_left(self._limits.deadline)):
                chunk = await self._chunks.__anext__()
        except _FORWARDING_ERRORS as e:
            raise UpstreamError(f'Response of the service broke off: {e!r}') from e
        finally:
            self._is_reading = False

        self._check_expiration()
        self._limits.add_chunk(chunk)
        return chunk

    async def read(self) -> bytes:
        return b''.join([chunk async for chunk in self])

    async def close(self) -> None:
        self._timer.cancel()
        try:
            await self._response.aclose()
        finally:
            self._on_close()

    async def aclose(self) -> None:
        await self.close()


async def _prepend(first_chunk: bytes, chunks: t.AsyncIterable[bytes]) -> t.AsyncIterator[bytes]:
    yield first_chunk
    async for chunk in chunks:
        yield chunk


class ServiceProxy(ProxyBase, t.Generic[CredentialsT]):
    """Forwards calls of methods that the server does not have to the service in the ``atproto-proxy`` header.

    Every forwarded call carries a new token for that service and that method. Calls of anonymous callers carry none.
    Methods that manage an account, such as ``com.atproto.server.*``, are never forwarded.

    Example:
        >>> proxy = ServiceProxy(
        ...     allow=[ProxyRule('did:web:api.bsky.app#bsky_appview', methods=['app.bsky.*'])],
        ...     auth=auth,
        ...     signer=lambda account: ProxySigner(account.did, account.private_key),
        ... )
        >>> server = XrpcServer(proxy=proxy)

    Args:
        allow: What may be forwarded. The first matching rule applies.
        auth: Authentication of callers.
        signer: Issuer of the tokens. A function chooses it by the credentials of the caller, and may return
            :obj:`None` to forward the call without a token. It is not called for anonymous callers. With one signer
            for everyone, services see all callers as this server.
        resolver: DID resolver, such as :attr:`atproto.IdResolver.did`. By default, documents are cached in memory.
        timeout: Seconds that the service may take to connect, to accept data or to send some.
        max_duration: Seconds for the whole call.
        max_response_size: Size of a response in bytes.
        max_calls_per_service: Calls at the same time to one DID that only a ``*`` rule allows, up to 50, which is
            also the limit for all such DIDs together. Further calls get 429. Services named by a rule have no limit.

    Raises:
        :class:`ValueError`: Nothing is allowed.
    """

    is_async = False

    def __init__(
        self,
        *,
        allow: t.Sequence[ProxyRule],
        auth: Auth[CredentialsT],
        signer: t.Union[ProxySigner, SignerCallback[CredentialsT]],
        resolver: t.Optional['BaseResolver'] = None,
        timeout: float = _DEFAULT_TIMEOUT,
        max_duration: float = _DEFAULT_MAX_DURATION,
        max_response_size: int = _DEFAULT_MAX_RESPONSE_SIZE,
        max_calls_per_service: int = _DEFAULT_MAX_CALLS_PER_SERVICE,
    ) -> None:
        resolver = DidResolver(cache=DidInMemoryCache()) if resolver is None else resolver
        issuers = Issuers(resolver, threading.Lock, _LOOKUPS_PER_MINUTE, _REFETCHES_PER_MINUTE)
        super().__init__(allow, auth, signer, issuers, timeout, max_duration, max_response_size, max_calls_per_service)
        self._transport: httpx.BaseTransport = GuardedTransport(is_public_address)
        self._private_transport: t.Optional[httpx.BaseTransport] = (
            GuardedTransport(is_any_address) if self._has_urls else None
        )

    def close(self) -> None:
        """Close connections to services."""
        self._transport.close()
        if self._private_transport is not None:
            self._private_transport.close()

    @te.override
    def _create_handler(self, target: _Target, has_body: bool) -> Handler:
        def forward_query(ctx: 'Context[CredentialsT]') -> Reply[t.Iterator[bytes]]:
            return run_flow(self._forward_flow(target, ctx, None))

        def forward_procedure(body: BodyStream, ctx: 'Context[CredentialsT]') -> Reply[t.Iterator[bytes]]:
            return run_flow(self._forward_flow(target, ctx, body))

        return forward_procedure if has_body else forward_query

    @te.override
    def _open_upload(self, body: BodyStream, first_chunk: bytes = b'') -> t.Iterator[bytes]:
        # `httpx` would call `read` of the body with a size
        chunks = iter(body.read_chunk, b'')
        return itertools.chain([first_chunk], chunks) if first_chunk else chunks

    @te.override
    def _send(self, request: httpx.Request, is_private: bool, deadline: float) -> httpx.Response:
        transport = (self._private_transport if is_private else None) or self._transport
        with use_deadline(deadline):
            return transport.handle_request(request)

    @te.override
    def _open_download(self, response: httpx.Response, limits: _Limits, on_close: t.Callable[[], None]) -> _Download:
        return _Download(response, limits, on_close)


class AsyncServiceProxy(ProxyBase, t.Generic[CredentialsT]):
    """Asynchronous counterpart of :class:`ServiceProxy`.

    Args:
        allow: What may be forwarded. The first matching rule applies.
        auth: Authentication of callers.
        signer: Issuer of the tokens, or a function that chooses it by the credentials of the caller.
        resolver: DID resolver, such as :attr:`atproto.AsyncIdResolver.did`. By default, documents are cached in
            memory.
        timeout: Seconds that the service may take to connect, to accept data or to send some.
        max_duration: Seconds for the whole call.
        max_response_size: Size of a response in bytes.
        max_calls_per_service: Calls at the same time to one DID that only a ``*`` rule allows, up to 50, which is
            also the limit for all such DIDs together. Further calls get 429. Services named by a rule have no limit.

    Raises:
        :class:`ValueError`: Nothing is allowed.
    """

    is_async = True

    def __init__(
        self,
        *,
        allow: t.Sequence[ProxyRule],
        auth: AsyncAuth[CredentialsT],
        signer: t.Union[ProxySigner, AsyncSignerCallback[CredentialsT]],
        resolver: t.Optional['AsyncBaseResolver'] = None,
        timeout: float = _DEFAULT_TIMEOUT,
        max_duration: float = _DEFAULT_MAX_DURATION,
        max_response_size: int = _DEFAULT_MAX_RESPONSE_SIZE,
        max_calls_per_service: int = _DEFAULT_MAX_CALLS_PER_SERVICE,
    ) -> None:
        resolver = AsyncDidResolver(cache=AsyncDidInMemoryCache()) if resolver is None else resolver
        issuers = Issuers(resolver, asyncio.Lock, _LOOKUPS_PER_MINUTE, _REFETCHES_PER_MINUTE)
        super().__init__(allow, auth, signer, issuers, timeout, max_duration, max_response_size, max_calls_per_service)
        self._transport: httpx.AsyncBaseTransport = AsyncGuardedTransport(is_public_address)
        self._private_transport: t.Optional[httpx.AsyncBaseTransport] = (
            AsyncGuardedTransport(is_any_address) if self._has_urls else None
        )

    async def close(self) -> None:
        """Close connections to services."""
        await self._transport.aclose()
        if self._private_transport is not None:
            await self._private_transport.aclose()

    @te.override
    def _create_handler(self, target: _Target, has_body: bool) -> Handler:
        async def forward_query(ctx: 'Context[CredentialsT]') -> Reply[t.AsyncIterator[bytes]]:
            return await run_flow_async(self._forward_flow(target, ctx, None))

        async def forward_procedure(
            body: AsyncBodyStream, ctx: 'Context[CredentialsT]'
        ) -> Reply[t.AsyncIterator[bytes]]:
            return await run_flow_async(self._forward_flow(target, ctx, body))

        return forward_procedure if has_body else forward_query

    @te.override
    def _open_upload(self, body: AsyncBodyStream, first_chunk: bytes = b'') -> t.AsyncIterator[bytes]:
        return _prepend(first_chunk, body) if first_chunk else body

    @te.override
    async def _send(self, request: httpx.Request, is_private: bool, deadline: float) -> httpx.Response:
        transport = (self._private_transport if is_private else None) or self._transport
        with anyio.fail_after(_get_time_left(deadline)):
            return await transport.handle_async_request(request)

    @te.override
    def _open_download(
        self, response: httpx.Response, limits: _Limits, on_close: t.Callable[[], None]
    ) -> _AsyncDownload:
        return _AsyncDownload(response, limits, on_close)
