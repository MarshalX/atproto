"""Synchronous router and server."""

import asyncio
import contextlib
import logging
import threading
import typing as t

import typing_extensions as te
from atproto_core._effects import Flow, run_flow
from atproto_lexicon.method import (
    Procedure,
    ProcedureModule,
    Query,
    QueryModule,
    Subscription,
    SubscriptionModule,
)

from atproto_server._base import ErrorCallback, HealthCallback, RouterBase, ServerBase, ValidateOutput
from atproto_server._lexicon import RuntimeMethod
from atproto_server._pipeline import handle_flow, handle_http_route_flow
from atproto_server.auth.base import NO_AUTH, Auth
from atproto_server.client_address import TrustedProxies
from atproto_server.context import Context
from atproto_server.http import (
    BodyStream,
    File,
    Redirect,
    Reply,
    ResponseStream,
    XrpcRequest,
    XrpcResponse,
    close_body,
    create_body_stream,
)
from atproto_server.middleware._base import CallMiddleware, RequestMiddleware
from atproto_server.routing import Limits
from atproto_server.subscriptions import SubscriptionSocket, serve_subscription

if t.TYPE_CHECKING:
    from atproto_lexicon.models import LexiconDoc

    from atproto_server.ext._http import SubscriptionsMode
    from atproto_server.ext.wsgi import WsgiApp
    from atproto_server.http import StreamErrorCallback
    from atproto_server.proxy import ServiceProxy

AuthT = te.TypeVar('AuthT', default=None)
CredentialsT = t.TypeVar('CredentialsT')
ParamsT = t.TypeVar('ParamsT')
DataT = t.TypeVar('DataT')
OutputT = t.TypeVar('OutputT')
MessageT = t.TypeVar('MessageT')

HandlerResult: te.TypeAlias = t.Union[
    OutputT, Reply[t.Union[OutputT, t.Iterator[bytes]]], t.Iterator[bytes], File, Redirect
]
NoInputHandler: te.TypeAlias = t.Callable[[Context[CredentialsT]], HandlerResult[OutputT]]
OneInputHandler: te.TypeAlias = t.Callable[[ParamsT, Context[CredentialsT]], HandlerResult[OutputT]]
TwoInputsHandler: te.TypeAlias = t.Callable[[ParamsT, DataT, Context[CredentialsT]], HandlerResult[OutputT]]
NoParamsSubscriber: te.TypeAlias = t.Callable[[Context[CredentialsT]], t.Iterator[MessageT]]
Subscriber: te.TypeAlias = t.Callable[[ParamsT, Context[CredentialsT]], t.Iterator[MessageT]]

CallNext: te.TypeAlias = t.Callable[[Context[object]], XrpcResponse]
Middleware: te.TypeAlias = t.Union[t.Callable[[Context[object], CallNext], XrpcResponse], CallMiddleware]
Lifespan: te.TypeAlias = t.Callable[[], t.Iterator[None]]

_MiddlewareT = t.TypeVar('_MiddlewareT', bound=Middleware)
_ServerMiddlewareT = t.TypeVar('_ServerMiddlewareT', bound=t.Union[Middleware, RequestMiddleware])
_LifespanT = t.TypeVar('_LifespanT', bound=Lifespan)
logger = logging.getLogger('atproto_server')

_T = t.TypeVar('_T')


class XrpcRouter(RouterBase, t.Generic[AuthT]):
    """Group of methods to include in :class:`XrpcServer`.

    Args:
        prefix_auth: Authentication of methods that are registered here without their own.
    """

    is_async = False

    def __init__(self, *, prefix_auth: t.Optional[Auth[AuthT]] = None) -> None:
        super().__init__(NO_AUTH if prefix_auth is None else prefix_auth)

    @t.overload
    def query(
        self,
        module: QueryModule[None, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[NoInputHandler[AuthT, OutputT]], NoInputHandler[AuthT, OutputT]]: ...

    @t.overload
    def query(
        self,
        module: QueryModule[None, OutputT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[NoInputHandler[CredentialsT, OutputT]], NoInputHandler[CredentialsT, OutputT]]: ...

    @t.overload
    def query(
        self,
        module: QueryModule[ParamsT, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[OneInputHandler[ParamsT, AuthT, OutputT]], OneInputHandler[ParamsT, AuthT, OutputT]]: ...

    @t.overload
    def query(
        self,
        module: QueryModule[ParamsT, OutputT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [OneInputHandler[ParamsT, CredentialsT, OutputT]], OneInputHandler[ParamsT, CredentialsT, OutputT]
    ]: ...

    def query(
        self,
        module: object,
        *,
        auth: t.Optional[Auth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Any:
        """Register the handler of a query.

        The handler takes the parameters, if the query has any, and the context.

        Args:
            module: Lexicon module of the query, such as ``models.AppBskyFeedGetFeedSkeleton``.
            auth: Authentication of callers. The one of the router by default.
            limits: Limits instead of those of the server.
            middleware: Middleware around this method only, outermost first.
        """
        return self._register(module, Query, auth=auth, limits=limits, middleware=middleware)

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, None, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[NoInputHandler[AuthT, OutputT]], NoInputHandler[AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, None, OutputT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[NoInputHandler[CredentialsT, OutputT]], NoInputHandler[CredentialsT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, None, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[OneInputHandler[ParamsT, AuthT, OutputT]], OneInputHandler[ParamsT, AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, None, OutputT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [OneInputHandler[ParamsT, CredentialsT, OutputT]], OneInputHandler[ParamsT, CredentialsT, OutputT]
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, bytes, OutputT],
        *,
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[OneInputHandler[BodyStream, AuthT, OutputT]], OneInputHandler[BodyStream, AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, bytes, OutputT],
        *,
        auth: Auth[CredentialsT],
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [OneInputHandler[BodyStream, CredentialsT, OutputT]], OneInputHandler[BodyStream, CredentialsT, OutputT]
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, bytes, OutputT],
        *,
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, BodyStream, AuthT, OutputT]], TwoInputsHandler[ParamsT, BodyStream, AuthT, OutputT]
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, bytes, OutputT],
        *,
        auth: Auth[CredentialsT],
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, BodyStream, CredentialsT, OutputT]],
        TwoInputsHandler[ParamsT, BodyStream, CredentialsT, OutputT],
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, DataT, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[OneInputHandler[DataT, AuthT, OutputT]], OneInputHandler[DataT, AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, DataT, OutputT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[OneInputHandler[DataT, CredentialsT, OutputT]], OneInputHandler[DataT, CredentialsT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, DataT, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, DataT, AuthT, OutputT]], TwoInputsHandler[ParamsT, DataT, AuthT, OutputT]
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, DataT, OutputT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, DataT, CredentialsT, OutputT]],
        TwoInputsHandler[ParamsT, DataT, CredentialsT, OutputT],
    ]: ...

    def procedure(
        self,
        module: object,
        *,
        auth: t.Optional[Auth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
        stream: bool = False,
    ) -> t.Any:
        """Register the handler of a procedure.

        The handler takes the parameters and the body, each only if the procedure has it, and the context.

        Args:
            module: Lexicon module of the procedure, such as ``models.ComAtprotoRepoUploadBlob``.
            auth: Authentication of callers. The one of the router by default.
            limits: Limits instead of those of the server.
            middleware: Middleware around this method only, outermost first.
            stream: Pass a raw body as :class:`BodyStream` instead of :obj:`bytes`.
        """
        return self._register(module, Procedure, auth=auth, limits=limits, middleware=middleware, stream=stream)

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[None, MessageT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[NoParamsSubscriber[AuthT, MessageT]], NoParamsSubscriber[AuthT, MessageT]]: ...

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[None, MessageT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[NoParamsSubscriber[CredentialsT, MessageT]], NoParamsSubscriber[CredentialsT, MessageT]]: ...

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[ParamsT, MessageT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[Subscriber[ParamsT, AuthT, MessageT]], Subscriber[ParamsT, AuthT, MessageT]]: ...

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[ParamsT, MessageT],
        *,
        auth: Auth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Callable[[Subscriber[ParamsT, CredentialsT, MessageT]], Subscriber[ParamsT, CredentialsT, MessageT]]: ...

    def subscription(
        self,
        module: object,
        *,
        auth: t.Optional[Auth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
    ) -> t.Any:
        """Register the handler of a subscription.

        The handler takes the parameters, if the subscription has any, and the context. It yields messages.

        A synchronous generator that waits for events must check ``ctx.cancelled``.

        Args:
            module: Lexicon module of the subscription, such as ``models.ComAtprotoLabelSubscribeLabels``.
            auth: Authentication of callers. The one of the router by default.
            limits: Limits instead of those of the server.
            middleware: Middleware around the handshake of this subscription, outermost first.
        """
        return self._register(module, Subscription, auth=auth, limits=limits, middleware=middleware)

    def add(
        self,
        module: object,
        handler: t.Callable[..., object],
        *,
        auth: t.Optional[Auth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
        stream: bool = False,
    ) -> None:
        """Register a handler of any kind of method.

        Type checkers do not compare the handler with the lexicon here. They do in ``server.query(module)(handler)``.

        Args:
            module: Lexicon module of the method.
            handler: Handler of the method.
            auth: Authentication of callers. The one of the router by default.
            limits: Limits instead of those of the server.
            middleware: Middleware around this method only, outermost first.
            stream: Pass a raw body as :class:`BodyStream` instead of :obj:`bytes`.
        """
        kinds = (Query, Procedure, Subscription)
        self._register(module, kinds, auth=auth, limits=limits, middleware=middleware, stream=stream)(handler)

    def add_lexicon(
        self,
        document: 'LexiconDoc',
        handler: t.Callable[..., object],
        *,
        dependencies: t.Iterable['LexiconDoc'] = (),
        auth: t.Optional[Auth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[Middleware] = (),
        stream: bool = False,
    ) -> None:
        """Register a handler of a method that has no generated module.

        Parameters, input, output and messages are dictionaries. Defaults of the input are not filled in.

        Args:
            document: Lexicon of the method.
            handler: Handler of the method.
            dependencies: Lexicons that the method refers to, and those that they refer to.
            auth: Authentication of callers. The one of the router by default.
            limits: Limits instead of those of the server.
            middleware: Middleware around this method only, outermost first.
            stream: Pass a raw body as :class:`BodyStream` instead of :obj:`bytes`.

        Raises:
            :class:`TypeError`: The lexicon does not describe a method, or the handler takes other arguments.
            :class:`LexiconCompilationError`: A dependency is missing.
        """
        method = RuntimeMethod(document, dependencies)
        self.add(method, handler, auth=auth, limits=limits, middleware=middleware, stream=stream)

    def include(self, router: 'XrpcRouter[t.Any]') -> None:
        """Take over everything that is registered in a router. The router cannot change afterwards.

        Methods keep the authentication of their router.
        """
        self._include(router)

    def middleware(self, function: _MiddlewareT) -> _MiddlewareT:
        """Wrap every method of this router. The first registered function is the outermost one."""
        return self._add_middleware(function)

    def lifespan(self, function: _LifespanT) -> _LifespanT:
        """Run a generator function around serving: the part before ``yield`` at startup, the rest at shutdown."""
        return self._add_lifespan(function)


class XrpcServer(XrpcRouter[AuthT], ServerBase):
    """XRPC server for WSGI and synchronous frameworks.

    Args:
        prefix_auth: Authentication of methods that are registered here without their own.
        limits: Limits of requests.
        validate_output: What to do with output that does not match its lexicon.
        health: Returns the JSON object for ``/xrpc/_health``.
        on_error: Called with an exception behind a response of 500 and above, and with the context if there is one.
        debug: Log names of errors that the lexicon does not declare.
        trusted_proxies: Addresses and networks of reverse proxies in front of the server. ``X-Forwarded-For`` is
            ignored unless one of them sends it.
        proxy: Passes calls with the ``atproto-proxy`` header on to other services.
    """

    def __init__(
        self,
        *,
        prefix_auth: t.Optional[Auth[AuthT]] = None,
        limits: t.Optional[Limits] = None,
        validate_output: ValidateOutput = 'log',
        health: t.Optional[HealthCallback] = None,
        on_error: t.Optional[ErrorCallback] = None,
        debug: bool = False,
        trusted_proxies: t.Union[t.Collection[str], TrustedProxies] = (),
        proxy: 't.Optional[ServiceProxy[t.Any]]' = None,
    ) -> None:
        super().__init__(prefix_auth=prefix_auth)
        self._configure(limits, validate_output, health, on_error, debug, trusted_proxies, proxy)
        self._lifespan: t.Optional[contextlib.ExitStack[t.Optional[bool]]] = None
        self._lifespan_lock = threading.Lock()

    @te.override
    def middleware(self, function: _ServerMiddlewareT) -> _ServerMiddlewareT:
        """Wrap every method of this server. The first registered function is the outermost one.

        ``CORS``, ``RequestId``, ``AccessLog``, ``Metrics`` and ``Tracing`` wrap everything that the server answers,
        and are outside of all others.
        """
        return self._add_middleware(function)

    def handle(self, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to a method. Errors become responses."""
        return run_flow(handle_flow(self, request))

    def handle_http_route(self, path: str, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to one of :attr:`http_routes`. Errors become responses."""
        return run_flow(handle_http_route_flow(self, path, request))

    async def connect(self, request: XrpcRequest, socket: SubscriptionSocket) -> None:
        """Serve one connection of a subscription until either side ends it. Handlers run in threads."""
        await serve_subscription(self, request, socket)

    def startup(self) -> None:
        """Run the first part of every lifespan. Does nothing when the server is already started.

        Concurrent calls wait for the first one. After a failure the next call tries again.
        """
        with self._lifespan_lock:
            if self._lifespan is not None:
                return

            with contextlib.ExitStack() as stack:
                for function in self._lifespans:
                    stack.enter_context(contextlib.contextmanager(function)())
                self._lifespan = stack.pop_all()

    def shutdown(self) -> None:
        """Run the second part of every lifespan in the reverse order. Concurrent calls wait for the first one."""
        with self._lifespan_lock:
            lifespan, self._lifespan = self._lifespan, None
            if lifespan is not None:
                lifespan.close()

    def wsgi(self, *, prefix: str = '/xrpc', subscriptions: 'SubscriptionsMode' = 'raise') -> 'WsgiApp':
        """Create a WSGI application.

        Args:
            prefix: Path in front of NSIDs. Empty when the application is mounted at ``/xrpc``.
            subscriptions: WSGI has no WebSocket. ``skip`` confirms that subscriptions are served separately,
                by :meth:`serve_subscriptions`.

        Raises:
            :class:`RuntimeError`: Subscriptions are registered and not skipped.
        """
        from atproto_server.ext.wsgi import WsgiApp

        return WsgiApp(self, prefix=prefix, subscriptions=subscriptions)

    def run(self, host: str = '127.0.0.1', port: int = 8000) -> None:
        """Serve with an installed WSGI server. For development.

        Raises:
            :class:`RuntimeError`: No suitable server is installed.
        """
        from atproto_server.ext.run import run_wsgi

        run_wsgi(self.wsgi(), host, port)

    def serve_subscriptions(self, host: str = '127.0.0.1', port: int = 8001) -> None:
        """Serve only subscriptions, next to a WSGI application, until interrupted."""
        from atproto_server.ext.websockets import serve_forever

        asyncio.run(serve_forever(self, host, port))

    @te.override
    def run_inner(self, flow: Flow[_T]) -> _T:
        return run_flow(flow)

    @te.override
    async def run_in_loop(self, flow: Flow[_T]) -> _T:
        return await asyncio.to_thread(run_flow, flow)

    @te.override
    def run_handler(self, flow: Flow[_T], timeout: float) -> _T:
        return run_flow(flow)

    @te.override
    def open_body(self, request: XrpcRequest, max_size: int, timeout: float) -> BodyStream:
        return create_body_stream(request, max_size, timeout)

    @te.override
    def open_response(self, chunks: t.Iterable[bytes], on_error: 'StreamErrorCallback') -> ResponseStream:
        return ResponseStream(chunks, on_error)

    @te.override
    def close_bodies(self, bodies: t.Sequence[object]) -> None:
        for body in bodies:
            try:
                close_body(body)
            except Exception:
                logger.exception('Failed to close a response body')

    @te.override
    def create_late_closer(self) -> t.Callable[[object], None]:
        return self._close_late

    def _close_late(self, body: object) -> None:
        self.close_bodies([body])
