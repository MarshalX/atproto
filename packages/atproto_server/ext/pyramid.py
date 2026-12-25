"""Pyramid adapter."""

import functools
import inspect
import typing as t

import typing_extensions as te

from atproto_server.auth.base import Auth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    SubscriptionsMode,
    authenticate_route,
    check_subscriptions,
    get_raw_request,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.wsgi import WsgiBody, WsgiLifespan, build_request, count_input, get_headers
from atproto_server.http import XrpcRequest, XrpcResponse

try:
    from pyramid.config import Configurator
    from pyramid.events import ApplicationCreated, NewRequest
    from pyramid.request import Request
    from pyramid.response import Response
    from pyramid.security import NO_PERMISSION_REQUIRED
except ImportError as e:
    raise missing_framework('pyramid') from e

if t.TYPE_CHECKING:
    from atproto_server.auth.oauth import OAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.server import XrpcServer

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_ContextT = t.TypeVar('_ContextT')
_ResultT = t.TypeVar('_ResultT')

_MIN_ARGUMENTS: t.Final = 2
_POSITIONAL: t.Final = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)


def mount_xrpc(
    config: Configurator, server: 'XrpcServer[t.Any]', *, subscriptions: SubscriptionsMode = 'raise'
) -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    The default permission and the CSRF check of the application do not apply to them. To serve them under a prefix,
    call this from a function for ``config.include()`` with ``route_prefix``.

    Lifespans of the server start with the first request, when a server that forks has already created its workers.
    They end when the process exits.

    Args:
        config: Configuration of the application.
        server: Server with everything registered.
        subscriptions: Pyramid has no WebSocket. ``skip`` confirms that subscriptions are served separately,
            by :meth:`XrpcServer.serve_subscriptions`.

    Raises:
        :class:`RuntimeError`: Subscriptions are registered and not skipped.
    """
    check_subscriptions(server, subscriptions)
    lifespan = WsgiLifespan(server)

    def serve_method(request: t.Any) -> Response:
        xrpc_request = _build_request(request, request.matchdict['nsid'].rstrip('/'))
        return _to_response(xrpc_request, server.handle(xrpc_request))

    def start_lifespan(_: NewRequest) -> None:
        lifespan.start()

    config.add_subscriber(start_lifespan, NewRequest)
    config.add_subscriber(_count_input_of, ApplicationCreated)
    _add_view(config, '/xrpc/{nsid:(?s:.*)}', serve_method)
    _add_http_routes(config, server)


def mount_oauth(config: Configurator, login: 'OAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        config: Configuration of the application.
        login: Login with everything configured.
    """
    config.add_subscriber(_count_input_of, ApplicationCreated)
    _add_http_routes(config, login)


def get_request(ctx: 'Context[t.Any]') -> Request:
    """Get the request that a method serves. Its body belongs to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method.
    """
    return get_raw_request(ctx, Request)


class _ViewClass(te.Protocol):
    request: t.Any


_ViewClassT = t.TypeVar('_ViewClassT', bound=_ViewClass)


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, view: t.Callable[[Request, _CredentialsT_co], _ResultT], /
    ) -> t.Callable[[Request], t.Union[_ResultT, Response]]: ...

    @t.overload
    def __call__(
        self, view: t.Callable[[_ViewClassT, _CredentialsT_co], _ResultT], /
    ) -> t.Callable[[_ViewClassT], t.Union[_ResultT, Response]]: ...

    @t.overload
    def __call__(
        self, view: t.Callable[[_ContextT, Request, _CredentialsT_co], _ResultT], /
    ) -> t.Callable[[_ContextT, Request], t.Union[_ResultT, Response]]: ...


def require_auth(auth: Auth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The view gets the credentials after its other arguments.

    It is a function of the request, a function of the context and the request, or a method of a view class that
    keeps the request in ``self.request``::

        @view_config(route_name='me', renderer='json')
        @require_auth(auth, lxm='com.example.me')
        def me(request: Request, user: ServiceCredentials) -> dict[str, str]: ...

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.

    Raises:
        :class:`TypeError`: The view is a class, or takes other arguments.
    """

    def decorator(view: t.Callable[..., t.Any]) -> t.Any:
        def call(request: Request, *args: t.Any) -> t.Any:
            xrpc_request = _build_request(request, '')
            try:
                credentials = authenticate_route(auth, xrpc_request, lxm)
            except XrpcServerError as e:
                return _to_response(xrpc_request, refuse_route(e))

            return view(*args, credentials)

        # Pyramid counts the arguments of a view to choose what to pass
        @functools.wraps(view)
        def call_with_request(request: t.Any) -> t.Any:
            return call(request if isinstance(request, Request) else request.request, request)

        @functools.wraps(view)
        def call_with_context(context: t.Any, request: Request) -> t.Any:
            return call(request, context, request)

        return call_with_context if _takes_context(view) else call_with_request

    return decorator


def _takes_context(view: t.Callable[..., t.Any]) -> bool:
    parameters = [p for p in inspect.signature(view).parameters.values() if p.kind in _POSITIONAL]
    required = [p for p in parameters if p.default is p.empty]
    if inspect.isclass(view) or len(parameters) < _MIN_ARGUMENTS or len(required) > _MIN_ARGUMENTS + 1:
        raise TypeError(
            'View must take (request, credentials) or (context, request, credentials). In a class, decorate its methods'
        )

    return len(required) > _MIN_ARGUMENTS or parameters[1].name == 'request'


def _count_input_of(event: t.Any) -> None:
    app = event.app
    create_request: t.Callable[..., Request] = app.request_factory

    def create_counted_request(environ: t.Dict[str, t.Any]) -> Request:
        count_input(environ)
        return create_request(environ)

    app.request_factory = create_counted_request


def _add_http_routes(config: Configurator, server: 't.Union[XrpcServer[t.Any], OAuthWebFlow]') -> None:
    for path in server.http_routes:
        _add_view(config, path + r'{end:\Z}', _create_view(server, path))


def _create_view(server: 't.Union[XrpcServer[t.Any], OAuthWebFlow]', path: str) -> t.Callable[[Request], Response]:
    def serve_http_route(request: Request) -> Response:
        xrpc_request = _build_request(request, '')
        return _to_response(xrpc_request, server.handle_http_route(path, xrpc_request))

    return serve_http_route


def _add_view(config: t.Any, pattern: str, view: t.Callable[[Request], Response]) -> None:
    name = f'atproto:{config.route_prefix or ""}:{pattern}'
    config.add_route(name, pattern)
    config.add_view(view, route_name=name, permission=NO_PERMISSION_REQUIRED, require_csrf=False)


def _build_request(request: t.Any, nsid: str) -> XrpcRequest:
    xrpc_request = build_request(request.environ, nsid, _get_kept_body(request))
    xrpc_request.raw = request
    return xrpc_request


def _get_kept_body(request: t.Any) -> t.Optional[t.BinaryIO]:
    if not request.is_body_seekable:
        return None

    body: t.BinaryIO = request.body_file_raw
    body.seek(0)
    return body


def _to_response(xrpc_request: XrpcRequest, response: XrpcResponse) -> Response:
    body = [response.body] if isinstance(response.body, bytes) else WsgiBody(xrpc_request, response.iter_body())
    return Response(app_iter=body, status=response.status, headerlist=get_headers(response))
