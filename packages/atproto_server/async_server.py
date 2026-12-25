"""Asynchronous router and server."""

import asyncio
import functools
import logging
import typing as t

import typing_extensions as te
from atproto_core._effects import Flow, run_flow_async
from atproto_core._timeouts import wait_for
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
from atproto_server._lifespans import LifespanRunner
from atproto_server._pipeline import handle_flow, handle_http_route_flow
from atproto_server.auth.base import NO_AUTH, AnyAuth
from atproto_server.client_address import TrustedProxies
from atproto_server.context import Context
from atproto_server.exceptions import HandlerTimeoutError
from atproto_server.http import (
    AsyncBodyStream,
    AsyncResponseStream,
    File,
    Redirect,
    Reply,
    XrpcRequest,
    XrpcResponse,
    close_body_async,
    create_async_body_stream,
)
from atproto_server.middleware._base import CallMiddleware, RequestMiddleware
from atproto_server.routing import Limits
from atproto_server.subscriptions import SubscriptionSocket, serve_subscription

if t.TYPE_CHECKING:
    from atproto_lexicon.models import LexiconDoc

    from atproto_server.ext.asgi import AsgiApp
    from atproto_server.http import StreamErrorCallback
    from atproto_server.proxy import AsyncServiceProxy

AuthT = te.TypeVar('AuthT', default=None)
CredentialsT = t.TypeVar('CredentialsT')
ParamsT = t.TypeVar('ParamsT')
DataT = t.TypeVar('DataT')
OutputT = t.TypeVar('OutputT')
MessageT = t.TypeVar('MessageT')

HandlerResult: te.TypeAlias = t.Union[
    OutputT,
    Reply[t.Union[OutputT, t.Iterator[bytes], t.AsyncIterator[bytes]]],
    t.Iterator[bytes],
    t.AsyncIterator[bytes],
    File,
    Redirect,
]
AsyncHandlerResult: te.TypeAlias = t.Union[HandlerResult[OutputT], t.Awaitable[HandlerResult[OutputT]]]
NoInputHandler: te.TypeAlias = t.Callable[[Context[CredentialsT]], AsyncHandlerResult[OutputT]]
OneInputHandler: te.TypeAlias = t.Callable[[ParamsT, Context[CredentialsT]], AsyncHandlerResult[OutputT]]
TwoInputsHandler: te.TypeAlias = t.Callable[[ParamsT, DataT, Context[CredentialsT]], AsyncHandlerResult[OutputT]]
MessageIterator: te.TypeAlias = t.Union[t.AsyncIterator[MessageT], t.Iterator[MessageT]]
NoParamsSubscriber: te.TypeAlias = t.Callable[[Context[CredentialsT]], MessageIterator[MessageT]]
Subscriber: te.TypeAlias = t.Callable[[ParamsT, Context[CredentialsT]], MessageIterator[MessageT]]

AsyncCallNext: te.TypeAlias = t.Callable[[Context[object]], t.Awaitable[XrpcResponse]]
AsyncMiddleware: te.TypeAlias = t.Union[
    t.Callable[[Context[object], AsyncCallNext], t.Awaitable[XrpcResponse]], CallMiddleware
]
AsyncLifespan: te.TypeAlias = t.Callable[[], t.AsyncIterator[None]]

_MiddlewareT = t.TypeVar('_MiddlewareT', bound=AsyncMiddleware)
_ServerMiddlewareT = t.TypeVar('_ServerMiddlewareT', bound=t.Union[AsyncMiddleware, RequestMiddleware])
_LifespanT = t.TypeVar('_LifespanT', bound=AsyncLifespan)
logger = logging.getLogger('atproto_server')

_T = t.TypeVar('_T')


async def _close_bodies(bodies: t.Sequence[object]) -> None:
    for body in bodies:
        try:
            await close_body_async(body)
        except Exception:
            logger.exception('Failed to close a response body')


def _close_late(loop: asyncio.AbstractEventLoop, body: object) -> None:
    closing = _close_bodies([body])
    try:
        asyncio.run_coroutine_threadsafe(closing, loop)
    except RuntimeError:
        # the event loop is closed
        closing.close()


class AsyncXrpcRouter(RouterBase, t.Generic[AuthT]):
    """Group of methods to include in :class:`AsyncXrpcServer`.

    Args:
        prefix_auth: Authentication of methods that are registered here without their own.
    """

    is_async = True

    def __init__(self, *, prefix_auth: t.Optional[AnyAuth[AuthT]] = None) -> None:
        super().__init__(NO_AUTH if prefix_auth is None else prefix_auth)

    @t.overload
    def query(
        self,
        module: QueryModule[None, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[NoInputHandler[AuthT, OutputT]], NoInputHandler[AuthT, OutputT]]: ...

    @t.overload
    def query(
        self,
        module: QueryModule[None, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[NoInputHandler[CredentialsT, OutputT]], NoInputHandler[CredentialsT, OutputT]]: ...

    @t.overload
    def query(
        self,
        module: QueryModule[ParamsT, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[OneInputHandler[ParamsT, AuthT, OutputT]], OneInputHandler[ParamsT, AuthT, OutputT]]: ...

    @t.overload
    def query(
        self,
        module: QueryModule[ParamsT, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [OneInputHandler[ParamsT, CredentialsT, OutputT]], OneInputHandler[ParamsT, CredentialsT, OutputT]
    ]: ...

    def query(
        self,
        module: object,
        *,
        auth: t.Optional[AnyAuth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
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
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[NoInputHandler[AuthT, OutputT]], NoInputHandler[AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, None, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[NoInputHandler[CredentialsT, OutputT]], NoInputHandler[CredentialsT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, None, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[OneInputHandler[ParamsT, AuthT, OutputT]], OneInputHandler[ParamsT, AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, None, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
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
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [OneInputHandler[AsyncBodyStream, AuthT, OutputT]], OneInputHandler[AsyncBodyStream, AuthT, OutputT]
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, bytes, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [OneInputHandler[AsyncBodyStream, CredentialsT, OutputT]],
        OneInputHandler[AsyncBodyStream, CredentialsT, OutputT],
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, bytes, OutputT],
        *,
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, AsyncBodyStream, AuthT, OutputT]],
        TwoInputsHandler[ParamsT, AsyncBodyStream, AuthT, OutputT],
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, bytes, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        stream: te.Literal[True],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, AsyncBodyStream, CredentialsT, OutputT]],
        TwoInputsHandler[ParamsT, AsyncBodyStream, CredentialsT, OutputT],
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, DataT, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[OneInputHandler[DataT, AuthT, OutputT]], OneInputHandler[DataT, AuthT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[None, DataT, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[OneInputHandler[DataT, CredentialsT, OutputT]], OneInputHandler[DataT, CredentialsT, OutputT]]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, DataT, OutputT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, DataT, AuthT, OutputT]], TwoInputsHandler[ParamsT, DataT, AuthT, OutputT]
    ]: ...

    @t.overload
    def procedure(
        self,
        module: ProcedureModule[ParamsT, DataT, OutputT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[
        [TwoInputsHandler[ParamsT, DataT, CredentialsT, OutputT]],
        TwoInputsHandler[ParamsT, DataT, CredentialsT, OutputT],
    ]: ...

    def procedure(
        self,
        module: object,
        *,
        auth: t.Optional[AnyAuth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
        stream: bool = False,
    ) -> t.Any:
        """Register the handler of a procedure.

        The handler takes the parameters and the body, each only if the procedure has it, and the context.

        Args:
            module: Lexicon module of the procedure, such as ``models.ComAtprotoRepoUploadBlob``.
            auth: Authentication of callers. The one of the router by default.
            limits: Limits instead of those of the server.
            middleware: Middleware around this method only, outermost first.
            stream: Pass a raw body as :class:`AsyncBodyStream` instead of :obj:`bytes`.
        """
        return self._register(module, Procedure, auth=auth, limits=limits, middleware=middleware, stream=stream)

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[None, MessageT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[NoParamsSubscriber[AuthT, MessageT]], NoParamsSubscriber[AuthT, MessageT]]: ...

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[None, MessageT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[NoParamsSubscriber[CredentialsT, MessageT]], NoParamsSubscriber[CredentialsT, MessageT]]: ...

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[ParamsT, MessageT],
        *,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[Subscriber[ParamsT, AuthT, MessageT]], Subscriber[ParamsT, AuthT, MessageT]]: ...

    @t.overload
    def subscription(
        self,
        module: SubscriptionModule[ParamsT, MessageT],
        *,
        auth: AnyAuth[CredentialsT],
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
    ) -> t.Callable[[Subscriber[ParamsT, CredentialsT, MessageT]], Subscriber[ParamsT, CredentialsT, MessageT]]: ...

    def subscription(
        self,
        module: object,
        *,
        auth: t.Optional[AnyAuth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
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
        auth: t.Optional[AnyAuth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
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
            stream: Pass a raw body as :class:`AsyncBodyStream` instead of :obj:`bytes`.
        """
        kinds = (Query, Procedure, Subscription)
        self._register(module, kinds, auth=auth, limits=limits, middleware=middleware, stream=stream)(handler)

    def add_lexicon(
        self,
        document: 'LexiconDoc',
        handler: t.Callable[..., object],
        *,
        dependencies: t.Iterable['LexiconDoc'] = (),
        auth: t.Optional[AnyAuth[t.Any]] = None,
        limits: t.Optional[Limits] = None,
        middleware: t.Sequence[AsyncMiddleware] = (),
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
            stream: Pass a raw body as :class:`AsyncBodyStream` instead of :obj:`bytes`.

        Raises:
            :class:`TypeError`: The lexicon does not describe a method, or the handler takes other arguments.
            :class:`LexiconCompilationError`: A dependency is missing.
        """
        method = RuntimeMethod(document, dependencies)
        self.add(method, handler, auth=auth, limits=limits, middleware=middleware, stream=stream)

    def include(self, router: 'AsyncXrpcRouter[t.Any]') -> None:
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


class AsyncXrpcServer(AsyncXrpcRouter[AuthT], ServerBase):
    """XRPC server for ASGI and asynchronous frameworks. Handlers that are not asynchronous run in threads.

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
        prefix_auth: t.Optional[AnyAuth[AuthT]] = None,
        limits: t.Optional[Limits] = None,
        validate_output: ValidateOutput = 'log',
        health: t.Optional[HealthCallback] = None,
        on_error: t.Optional[ErrorCallback] = None,
        debug: bool = False,
        trusted_proxies: t.Union[t.Collection[str], TrustedProxies] = (),
        proxy: 't.Optional[AsyncServiceProxy[t.Any]]' = None,
    ) -> None:
        super().__init__(prefix_auth=prefix_auth)
        self._configure(limits, validate_output, health, on_error, debug, trusted_proxies, proxy)
        self._lifespan_runner = LifespanRunner()
        self._closing: t.Set[asyncio.Future[None]] = set()

    @te.override
    def middleware(self, function: _ServerMiddlewareT) -> _ServerMiddlewareT:
        """Wrap every method of this server. The first registered function is the outermost one.

        ``CORS``, ``RequestId``, ``AccessLog``, ``Metrics`` and ``Tracing`` wrap everything that the server answers,
        and are outside of all others.
        """
        return self._add_middleware(function)

    async def handle(self, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to a method. Errors become responses.

        An adapter cancels the call when the client disconnects.
        """
        return await self._answer(request, handle_flow(self, request))

    async def handle_http_route(self, path: str, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to one of :attr:`http_routes`. Errors become responses."""
        return await self._answer(request, handle_http_route_flow(self, path, request))

    async def connect(self, request: XrpcRequest, socket: SubscriptionSocket) -> None:
        """Serve one connection of a subscription until either side ends it."""
        await serve_subscription(self, request, socket)

    async def startup(self) -> None:
        """Run the first part of every lifespan. Does nothing when the server is already started.

        Concurrent calls wait for the first one. After a failure the next call tries again. Lifespans run in a task of
        their own, so they do not end with the caller.
        """
        await self._lifespan_runner.start(self._lifespans)

    async def shutdown(self) -> None:
        """Run the second part of every lifespan in the reverse order. Concurrent calls wait for the first one."""
        await self._lifespan_runner.stop()

    def asgi(self, *, prefix: str = '/xrpc') -> 'AsgiApp':
        """Create an ASGI application.

        Lifespans start with the first request when the ASGI server has no lifespan protocol, as ``daphne``, or when
        a framework that mounts the application does not pass it on. Nothing finishes them then: call
        :meth:`shutdown` in a hook of the framework if they must finish.

        Args:
            prefix: Path in front of NSIDs. Empty when the application is mounted at ``/xrpc``.
        """
        from atproto_server.ext.asgi import AsgiApp

        return AsgiApp(self, prefix=prefix)

    def run(self, host: str = '127.0.0.1', port: int = 8000) -> None:
        """Serve with an installed ASGI server. For development.

        Raises:
            :class:`RuntimeError`: No suitable server is installed.
        """
        from atproto_server.ext.run import run_asgi

        run_asgi(self.asgi(), host, port)

    async def serve_subscriptions(self, host: str = '127.0.0.1', port: int = 8001) -> None:
        """Serve only subscriptions until cancelled."""
        from atproto_server.ext.websockets import serve_forever

        await serve_forever(self, host, port)

    @te.override
    def run_inner(self, flow: Flow[_T]) -> t.Awaitable[_T]:
        return run_flow_async(flow)

    @te.override
    async def run_in_loop(self, flow: Flow[_T]) -> _T:
        return await run_flow_async(flow)

    @te.override
    async def run_handler(self, flow: Flow[_T], timeout: float) -> _T:
        own_failures: t.List[Exception] = []

        async def run() -> _T:
            try:
                return await run_flow_async(flow)
            except asyncio.TimeoutError as e:
                own_failures.append(e)
                raise

        try:
            return await wait_for(run(), timeout)
        except asyncio.TimeoutError as e:
            if own_failures:
                raise
            raise HandlerTimeoutError from e

    @te.override
    def open_body(self, request: XrpcRequest, max_size: int, timeout: float) -> AsyncBodyStream:
        return create_async_body_stream(request, max_size, timeout)

    @te.override
    def open_response(
        self, chunks: t.Union[t.Iterable[bytes], t.AsyncIterable[bytes]], on_error: 'StreamErrorCallback'
    ) -> AsyncResponseStream:
        return AsyncResponseStream(chunks, on_error)

    @te.override
    async def close_bodies(self, bodies: t.Sequence[object]) -> None:
        # the client may leave while the bodies are closed
        task = asyncio.ensure_future(_close_bodies(bodies))
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)
        await asyncio.shield(task)

    @te.override
    def create_late_closer(self) -> t.Callable[[object], None]:
        return functools.partial(_close_late, asyncio.get_running_loop())

    async def _answer(self, request: XrpcRequest, flow: Flow[XrpcResponse]) -> XrpcResponse:
        try:
            return await run_flow_async(flow)
        except asyncio.CancelledError:
            request.cancelled = True
            raise
