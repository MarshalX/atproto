"""Flask adapter."""

import functools
import io
import typing as t

import typing_extensions as te

from atproto_server.auth.base import Auth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import (
    HTTP_METHODS,
    SubscriptionsMode,
    authenticate_route,
    check_subscriptions,
    check_view,
    get_raw_request,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.wsgi import WsgiBody, WsgiLifespan, build_request, count_input, get_headers
from atproto_server.http import XrpcRequest, XrpcResponse

try:
    from flask import Blueprint, Flask, Request, Response, current_app, request
except ImportError as e:
    raise missing_framework('flask') from e

if t.TYPE_CHECKING:
    from atproto_server.auth.oauth import OAuthWebFlow
    from atproto_server.context import Context
    from atproto_server.server import XrpcServer

_CredentialsT = t.TypeVar('_CredentialsT')
_CredentialsT_co = t.TypeVar('_CredentialsT_co', covariant=True)
_OwnerT = t.TypeVar('_OwnerT')
_ResultT = t.TypeVar('_ResultT')
_P = te.ParamSpec('_P')

# Flask itself answers OPTIONS, which its CORS extensions rely on, unless the server does it
_FLASK_METHODS: t.Final = tuple(method for method in HTTP_METHODS if method != 'OPTIONS')


def mount_xrpc(
    app: t.Union[Flask, Blueprint], server: 'XrpcServer[t.Any]', *, subscriptions: SubscriptionsMode = 'raise'
) -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    Lifespans of the server start with the first request, when a server that forks has already created its workers.
    They end when the process exits.

    Args:
        app: Application, or a blueprint to serve everything under its ``url_prefix``.
        server: Server with everything registered.
        subscriptions: Flask has no WebSocket. ``skip`` confirms that subscriptions are served separately,
            by :meth:`XrpcServer.serve_subscriptions`.

    Raises:
        :class:`RuntimeError`: Subscriptions are registered and not skipped.
    """
    check_subscriptions(server, subscriptions)

    def serve_method(nsid: str) -> Response:
        xrpc_request = _build_request(nsid.rstrip('/'))
        return _to_response(xrpc_request, server.handle(xrpc_request))

    _count_input_of(app)
    app.before_request(WsgiLifespan(server).start)
    methods = HTTP_METHODS if server.answers_options else _FLASK_METHODS
    app.add_url_rule('/xrpc/<path:nsid>', 'xrpc', serve_method, methods=methods)
    _add_http_routes(app, server, methods)


def mount_oauth(app: t.Union[Flask, Blueprint], login: 'OAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application, or a blueprint to serve everything under its ``url_prefix``.
        login: Login with everything configured.
    """
    _count_input_of(app)
    _add_http_routes(app, login, _FLASK_METHODS)


def get_request(ctx: 'Context[t.Any]') -> Request:
    """Get the request that a method serves. Its body belongs to the server.

    Raises:
        :class:`TypeError`: Another framework serves the method.
    """
    return get_raw_request(ctx, Request)


class _Guard(te.Protocol[_CredentialsT_co]):
    @t.overload
    def __call__(
        self, view: t.Callable[te.Concatenate[_CredentialsT_co, _P], _ResultT], /
    ) -> t.Callable[_P, t.Union[_ResultT, Response]]: ...

    @t.overload
    def __call__(
        self, view: t.Callable[te.Concatenate[_OwnerT, _CredentialsT_co, _P], _ResultT], /
    ) -> t.Callable[te.Concatenate[_OwnerT, _P], t.Union[_ResultT, Response]]: ...


def require_auth(auth: Auth[_CredentialsT], *, lxm: str = '') -> _Guard[_CredentialsT]:
    """Authenticate callers of an ordinary route. The view gets the credentials first.

    A method of a class gets them after ``self``.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    def decorator(view: t.Callable[..., t.Any]) -> t.Any:
        check_view(view)

        @functools.wraps(view)
        def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
            xrpc_request = _build_request('')
            try:
                credentials = authenticate_route(auth, xrpc_request, lxm)
            except XrpcServerError as e:
                return _to_response(xrpc_request, refuse_route(e))

            # Flask passes arguments of a route by name, so a positional one can only be `self`
            return current_app.ensure_sync(view)(*args, credentials, **kwargs)

        return wrapper

    return decorator


def _add_http_routes(
    app: t.Union[Flask, Blueprint], server: 't.Union[XrpcServer[t.Any], OAuthWebFlow]', methods: t.Sequence[str]
) -> None:
    for path in server.http_routes:
        # a blueprint refuses dots in names
        endpoint = f'atproto:{path.replace(".", "_")}'
        app.add_url_rule(path, endpoint, _create_view(server, path), methods=methods)


def _create_view(server: 't.Union[XrpcServer[t.Any], OAuthWebFlow]', path: str) -> t.Callable[[], Response]:
    def serve_http_route() -> Response:
        xrpc_request = _build_request('')
        return _to_response(xrpc_request, server.handle_http_route(path, xrpc_request))

    return serve_http_route


def _build_request(nsid: str) -> XrpcRequest:
    xrpc_request = build_request(request.environ, nsid, _get_kept_body(request))
    xrpc_request.raw = t.cast('t.Any', request)._get_current_object()
    return xrpc_request


def _get_kept_body(flask_request: Request) -> t.Optional[t.BinaryIO]:
    cached = flask_request.__dict__.get('_cached_data')
    return None if cached is None else io.BytesIO(cached)


def _count_input_of(app: t.Union[Flask, Blueprint]) -> None:
    if isinstance(app, Blueprint):
        app.record_once(lambda state: _wrap_application(state.app))
    else:
        _wrap_application(app)


def _wrap_application(app: t.Any) -> None:
    serve: t.Callable[..., t.Iterable[bytes]] = app.wsgi_app

    def serve_counted(environ: t.Dict[str, t.Any], start_response: t.Callable[..., t.Any]) -> t.Iterable[bytes]:
        count_input(environ)
        return serve(environ, start_response)

    app.wsgi_app = serve_counted


class _Response(Response):
    default_mimetype = None


def _to_response(xrpc_request: XrpcRequest, response: XrpcResponse) -> Response:
    body = [response.body] if isinstance(response.body, bytes) else WsgiBody(xrpc_request, response.iter_body())
    converted = _Response(body, response.status, get_headers(response))
    # an answer to HEAD has the length only if the server knows that of the whole body
    converted.automatically_set_content_length = xrpc_request.method != 'HEAD'
    return converted
