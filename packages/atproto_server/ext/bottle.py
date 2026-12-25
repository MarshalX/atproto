"""Bottle adapter."""

import functools
import typing as t

import typing_extensions as te

from atproto_server.auth.base import Auth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    SubscriptionsMode,
    already_mounted,
    authenticate_route,
    check_subscriptions,
    check_view,
    get_raw_request,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.wsgi import WsgiBody, WsgiLifespan, build_request, get_headers
from atproto_server.http import XrpcRequest, XrpcResponse

try:
    from bottle import BaseRequest, Bottle, HTTPResponse, request
except ImportError as e:
    raise missing_framework('bottle') from e

if t.TYPE_CHECKING:
    from atproto_server.auth.oauth import OAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.server import XrpcServer

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_OwnerT = t.TypeVar('_OwnerT')
_ResultT = t.TypeVar('_ResultT')
_P = te.ParamSpec('_P')

_ANY_HTTP_METHOD: t.Final = 'ANY'
_XRPC_RULE: t.Final = '/xrpc/<nsid:re:(?s:.*)>'


def mount_xrpc(app: Bottle, server: 'XrpcServer[t.Any]', *, subscriptions: SubscriptionsMode = 'raise') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    To serve them under a prefix, mount them into an application for ``app.mount()``.

    Lifespans of the server start with the first request, when a server that forks has already created its workers.
    They end when the process exits.

    Args:
        app: Application.
        server: Server with everything registered.
        subscriptions: Bottle has no WebSocket. ``skip`` confirms that subscriptions are served separately,
            by :meth:`XrpcServer.serve_subscriptions`.

    Raises:
        :class:`RuntimeError`: The application already has a server, or subscriptions are registered and not skipped.
    """
    check_subscriptions(server, subscriptions)
    routes: t.List[t.Any] = app.routes
    if any(route.rule == _XRPC_RULE for route in routes):
        raise already_mounted()

    lifespan = WsgiLifespan(server)

    def serve_method(nsid: str) -> HTTPResponse:
        lifespan.start()
        xrpc_request = _build_request(nsid.rstrip('/'))
        return _to_response(xrpc_request, server.handle(xrpc_request))

    # hooks of an application do not run when it is mounted into another one, so it starts in the handlers as well
    app.add_hook('before_request', lifespan.start)
    app.route(_XRPC_RULE, _ANY_HTTP_METHOD, serve_method)
    _add_http_routes(app, server, lifespan.start)


def mount_oauth(app: Bottle, login: 'OAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application.
        login: Login with everything configured.
    """
    _add_http_routes(app, login)


def get_request(ctx: 'Context[t.Any]') -> BaseRequest:
    """Get the request that a method serves. Its body belongs to the server.

    It is ``bottle.request``, so another thread does not see it.

    Raises:
        :class:`TypeError`: Another framework serves the method.
    """
    return get_raw_request(ctx, BaseRequest)


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, callback: t.Callable[te.Concatenate[_CredentialsT_co, _P], _ResultT], /
    ) -> t.Callable[_P, t.Union[_ResultT, HTTPResponse]]: ...

    @t.overload
    def __call__(
        self, callback: t.Callable[te.Concatenate[_OwnerT, _CredentialsT_co, _P], _ResultT], /
    ) -> t.Callable[te.Concatenate[_OwnerT, _P], t.Union[_ResultT, HTTPResponse]]: ...


def require_auth(auth: Auth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The callback gets the credentials first.

    A method of a class gets them after ``self``.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(callback: t.Callable[..., t.Any]) -> t.Any:
        check_view(callback)

        @functools.wraps(callback)
        def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
            xrpc_request = _build_request('')
            try:
                credentials = authenticate_route(auth, xrpc_request, lxm)
            except XrpcServerError as e:
                return _to_response(xrpc_request, refuse_route(e))

            # Bottle passes arguments of a route by name, so a positional one can only be `self`
            return callback(*args, credentials, **kwargs)

        return wrapper

    return decorator


def _add_http_routes(
    app: Bottle, server: 't.Union[XrpcServer[t.Any], OAuthWebFlow]', start: t.Optional[t.Callable[[], None]] = None
) -> None:
    def serve_http_route(path: str) -> HTTPResponse:
        if start is not None:
            start()

        xrpc_request = _build_request('')
        return _to_response(xrpc_request, server.handle_http_route(path, xrpc_request))

    for path in server.http_routes:
        app.route(path, _ANY_HTTP_METHOD, functools.partial(serve_http_route, path))


def _build_request(nsid: str) -> XrpcRequest:
    # Bottle decodes PATH_INFO, which WSGI keeps in latin-1
    environ = {**request.environ, 'PATH_INFO': request.environ['bottle.raw_path']}
    body = t.cast('t.BinaryIO', request.body) if 'bottle.request.body' in environ else None
    xrpc_request = build_request(environ, nsid, body)
    xrpc_request.raw = request
    return xrpc_request


def _to_response(xrpc_request: XrpcRequest, response: XrpcResponse) -> HTTPResponse:
    body = response.body if isinstance(response.body, bytes) else WsgiBody(xrpc_request, response.iter_body())
    return HTTPResponse(body, response.status, get_headers(response))
