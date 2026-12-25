"""Registration and settings shared by the synchronous and the asynchronous server."""

import inspect
import sys
import typing as t

import typing_extensions as te
from atproto_core._effects import Flow

from atproto_server._calls import is_async_callable
from atproto_server._lexicon import RuntimeMethod
from atproto_server.auth.base import AsyncAuth, Auth
from atproto_server.client_address import TrustedProxies
from atproto_server.exceptions import XrpcServerError
from atproto_server.http import AsyncBodyStream, AsyncResponseStream, BodyStream, ResponseStream, XrpcRequest
from atproto_server.middleware._base import CallMiddleware, RequestMiddleware
from atproto_server.params import ParamsParser
from atproto_server.routing import (
    AnyAuth,
    AnyMiddleware,
    Handler,
    Limits,
    Method,
    Route,
    check_handler_arguments,
    get_method,
    normalize_nsid,
)

if t.TYPE_CHECKING:
    from atproto_server.context import Context
    from atproto_server.http import StreamErrorCallback
    from atproto_server.openapi import SecuritySchemes
    from atproto_server.proxy import ProxyBase

ValidateOutput: te.TypeAlias = te.Literal['raise', 'log', 'off']
ErrorCallback: te.TypeAlias = t.Callable[[Exception, t.Optional['Context[t.Any]']], t.Any]
HealthCallback: te.TypeAlias = t.Callable[[], t.Any]
ErrorMapper: te.TypeAlias = t.Callable[[t.Any], XrpcServerError]

_T = t.TypeVar('_T')
_HandlerT = t.TypeVar('_HandlerT', bound=Handler)
_FunctionT = t.TypeVar('_FunctionT', bound=t.Callable[..., t.Any])
_MiddlewareT = t.TypeVar('_MiddlewareT')
_ErrorT = t.TypeVar('_ErrorT', bound=Exception)
_MapperT = t.TypeVar('_MapperT', bound=ErrorMapper)


class RouterBase:
    """Table of methods."""

    #: Whether handlers may be asynchronous.
    is_async: t.ClassVar[bool]

    def __init__(self, prefix_auth: AnyAuth) -> None:
        self._check_auth(prefix_auth)
        self._default_auth = prefix_auth
        self._middleware: t.List[AnyMiddleware] = []
        self._lifespans: t.List[t.Callable[[], t.Any]] = []
        self._is_included = False
        #: Registered methods by NSID.
        self.routes: t.Dict[str, Route] = {}
        #: Handlers of paths outside of XRPC, such as ``/.well-known/did.json``.
        self.http_routes: t.Dict[str, t.Callable[[XrpcRequest], t.Any]] = {}

    def _register(
        self,
        module: object,
        kind: t.Union[t.Type[Method], t.Tuple[t.Type[Method], ...]],
        *,
        auth: t.Optional[AnyAuth],
        limits: t.Optional[Limits],
        middleware: t.Sequence[AnyMiddleware],
        stream: bool = False,
    ) -> t.Callable[[_HandlerT], _HandlerT]:
        """Check what is known before the handler and return a decorator for it."""
        method = get_method(module)
        runtime = module if isinstance(module, RuntimeMethod) else None
        if not isinstance(method, kind):
            raise TypeError(f'{method.nsid} is a {type(method).__name__.lower()}')
        if stream and getattr(method, 'input_ref', None) is not bytes:
            raise TypeError(f'{method.nsid} has no raw input to stream')

        auth = self._default_auth if auth is None else auth
        self._check_auth(auth)
        for function in middleware:
            self._check_middleware(function)

        def decorator(handler: _HandlerT) -> _HandlerT:
            is_async = is_async_callable(handler)
            if is_async and not self.is_async:
                raise TypeError(f'Handler of {method.nsid} is asynchronous, which needs AsyncXrpcServer')

            check_handler_arguments(method, handler)
            self._add_route(
                Route(
                    method=method,
                    handler=handler,
                    is_async=is_async,
                    auth=auth,
                    params=runtime or ParamsParser(method.params),
                    limits=limits,
                    middleware=tuple(middleware),
                    is_streamed=stream,
                    runtime=runtime,
                )
            )
            return handler

        return decorator

    def _add_route(self, route: Route) -> None:
        self._check_not_included()

        nsid = normalize_nsid(route.method.nsid)
        if nsid in self.routes:
            raise ValueError(f'Method {nsid} is already registered')

        self.routes[nsid] = route

    def _include(self, router: 'RouterBase') -> None:
        self._check_not_included()
        if router.is_async is not self.is_async:
            raise TypeError('Synchronous and asynchronous routers cannot be mixed')

        repeated_paths = self.http_routes.keys() & router.http_routes.keys()
        if repeated_paths:
            raise ValueError(f'Paths are already registered: {", ".join(sorted(repeated_paths))}')

        for route in router.routes.values():
            self._add_route(route.with_outer_middleware(router._middleware))

        self.http_routes.update(router.http_routes)
        self._lifespans.extend(router._lifespans)
        router._is_included = True

    def _add_middleware(self, function: _MiddlewareT) -> _MiddlewareT:
        self._check_not_included()
        self._check_middleware(function)
        self._middleware.append(t.cast('AnyMiddleware', function))
        return function

    def _add_lifespan(self, function: _FunctionT) -> _FunctionT:
        self._check_not_included()
        is_expected = inspect.isasyncgenfunction if self.is_async else inspect.isgeneratorfunction
        if not is_expected(function):
            raise TypeError(f'Lifespan must be {"an asynchronous" if self.is_async else "a"} generator function')

        self._lifespans.append(function)
        return function

    def _check_not_included(self) -> None:
        if self._is_included:
            raise RuntimeError('Router is already included, so the server would not see the change')

    def _check_auth(self, auth: object) -> None:
        if not isinstance(auth, (Auth, AsyncAuth) if self.is_async else Auth):
            raise TypeError(f'{type(auth).__name__} cannot authenticate requests of {type(self).__name__}')

    def _check_middleware(self, function: object) -> None:
        if isinstance(function, CallMiddleware):
            if function.needs_async and not self.is_async:
                raise TypeError(f'{type(function).__name__} needs AsyncXrpcServer')

            return
        if isinstance(function, RequestMiddleware):
            raise TypeError(f'{type(function).__name__} works only around a whole server')
        if not callable(function):
            raise TypeError('Middleware must be a function or an object from atproto_server.middleware')

        if is_async_callable(function) is not self.is_async:
            raise TypeError(f'Middleware must {"" if self.is_async else "not "}be asynchronous')


class ServerBase(RouterBase):
    """Settings and the parts that flows need from a server."""

    def __init__(self, prefix_auth: AnyAuth) -> None:
        super().__init__(prefix_auth)
        self.limits = Limits()
        self.validate_output: ValidateOutput = 'log'
        self.health: t.Optional[HealthCallback] = None
        self.on_error: t.Optional[ErrorCallback] = None
        self.debug = False
        self.error_mappers: t.Dict[t.Type[Exception], ErrorMapper] = {}
        self.trusted_proxies: t.Optional[TrustedProxies] = None
        self.proxy: t.Optional[ProxyBase] = None
        #: Middleware around everything, outermost first.
        self.request_middleware: t.List[RequestMiddleware] = []

    def _configure(
        self,
        limits: t.Optional[Limits],
        validate_output: ValidateOutput,
        health: t.Optional[HealthCallback],
        on_error: t.Optional[ErrorCallback],
        debug: bool,
        trusted_proxies: t.Union[t.Collection[str], TrustedProxies],
        proxy: 't.Optional[ProxyBase]',
    ) -> None:
        if proxy is not None and proxy.is_async is not self.is_async:
            raise TypeError(f'{type(proxy).__name__} does not work in {type(self).__name__}')

        for callback in (health, on_error):
            if callback is not None and is_async_callable(callback) and not self.is_async:
                raise TypeError('Synchronous server cannot call an asynchronous function')

        if limits is not None:
            self.limits = limits
        self.validate_output = validate_output
        self.health = health
        self.on_error = on_error
        self.debug = debug
        self.proxy = proxy
        if isinstance(trusted_proxies, TrustedProxies):
            self.trusted_proxies = trusted_proxies
        elif trusted_proxies:
            self.trusted_proxies = TrustedProxies(trusted_proxies)

    @te.override
    def _add_middleware(self, function: _MiddlewareT) -> _MiddlewareT:
        if not isinstance(function, RequestMiddleware):
            return super()._add_middleware(function)

        self.request_middleware.append(function)
        return function

    @property
    def server_middleware(self) -> t.Sequence[AnyMiddleware]:
        """Middleware around every method."""
        return self._middleware

    @property
    def answers_options(self) -> bool:
        """Whether adapters should leave ``OPTIONS`` requests to the server."""
        return any(middleware.answers_options for middleware in self.request_middleware)

    @property
    def has_subscriptions(self) -> bool:
        """Whether any registered method needs WebSocket."""
        return any(route.is_subscription for route in self.routes.values())

    def exception_handler(self, error_type: t.Type[_ErrorT]) -> t.Callable[[_MapperT], _MapperT]:
        """Decorate a function that converts an exception of the application to :class:`XrpcServerError`.

        It also gets subclasses that have no function of their own.

        Args:
            error_type: Type of the exception.
        """

        def decorator(mapper: _MapperT) -> _MapperT:
            if is_async_callable(mapper):
                raise TypeError('Exception handler must not be asynchronous')

            self.error_mappers[error_type] = mapper
            return mapper

        return decorator

    def missing(self, ids: object, prefix: str = '') -> t.List[str]:
        """List methods of lexicons that have no handler.

        Args:
            ids: Registry of NSIDs of a models package, such as ``models.ids``.
            prefix: Only look at NSIDs that start with it.

        Returns:
            :obj:`list` of :obj:`str`: NSIDs in alphabetical order.
        """
        models = sys.modules[type(ids).__module__]
        nsids = {alias: nsid for alias, nsid in vars(type(ids)).items() if not alias.startswith('_')}

        return sorted(
            nsid
            for alias, nsid in nsids.items()
            if nsid.startswith(prefix)
            and normalize_nsid(nsid) not in self.routes
            and _is_method(getattr(models, alias, None))
        )

    def openapi(
        self,
        *,
        title: str,
        version: str,
        description: t.Optional[str] = None,
        server_url: t.Optional[str] = None,
        methods: t.Optional[t.Collection[str]] = None,
        prefix: str = '/xrpc',
        security_schemes: 't.Optional[SecuritySchemes]' = None,
    ) -> t.Dict[str, t.Any]:
        """Describe the registered methods as an OpenAPI 3.1 document.

        Warning:
            The server does not publish the document. It names internal methods too, unless ``methods`` leaves them out.

        Args:
            title: Name of the API.
            version: Version of the API.
            description: Description of the API.
            server_url: URL of the server.
            methods: Methods to describe: NSIDs or namespaces such as ``app.bsky.*``. All of them by default.
            prefix: Path before the NSID.
            security_schemes: OpenAPI security schemes of your own authentication classes.

        Returns:
            :obj:`dict`: Document that is ready to be converted to JSON.
        """
        from atproto_server.openapi import build_openapi

        return build_openapi(
            self.routes.values(),
            title=title,
            version=version,
            description=description,
            server_url=server_url,
            methods=methods,
            prefix=prefix,
            security_schemes=security_schemes,
        )

    def run_inner(self, flow: Flow[t.Any]) -> t.Any:
        """Run a flow inside of another one. The asynchronous server returns an awaitable."""
        raise NotImplementedError

    async def run_in_loop(self, flow: Flow[_T]) -> _T:
        """Run a flow from an event loop, which subscriptions of both servers do."""
        raise NotImplementedError

    def run_handler(self, flow: Flow[t.Any], timeout: float) -> t.Any:
        """Run a flow that calls a handler. The asynchronous server returns an awaitable and stops it in time.

        Raises:
            :class:`HandlerTimeoutError`: The handler was stopped.
        """
        raise NotImplementedError

    def open_body(self, request: XrpcRequest, max_size: int, timeout: float) -> t.Union[BodyStream, AsyncBodyStream]:
        """Limit the body of a request."""
        raise NotImplementedError

    def open_response(
        self, chunks: t.Any, on_error: 'StreamErrorCallback'
    ) -> t.Union[ResponseStream, AsyncResponseStream]:
        """Prepare a response body that is sent in parts."""
        raise NotImplementedError

    def close_bodies(self, bodies: t.Sequence[object]) -> t.Any:
        """Close bodies that are not sent. Failures are only logged. The asynchronous server returns an awaitable."""
        raise NotImplementedError

    def create_late_closer(self) -> t.Callable[[object], None]:
        """Get a function that closes a body from the thread of a handler that nobody waits for any more."""
        raise NotImplementedError


def _is_method(module: object) -> bool:
    try:
        get_method(module)
    except TypeError:
        return False

    return True
