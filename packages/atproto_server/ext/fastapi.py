"""FastAPI adapter."""

import typing as t

from atproto_server.auth.base import AnyAuth
from atproto_server.exceptions import XrpcServerError
from atproto_server.ext._http import authenticate_route_async, missing_framework, refuse_route
from atproto_server.ext.asgi import build_request

try:
    from fastapi import Depends, FastAPI, HTTPException
except ImportError as e:
    raise missing_framework('fastapi') from e

from starlette.requests import HTTPConnection, Request

from atproto_server.ext import starlette as _starlette
from atproto_server.ext.starlette import get_request, get_websocket

if t.TYPE_CHECKING:
    from starlette.responses import Response

    from atproto_server.async_server import AsyncXrpcServer
    from atproto_server.auth.oauth import AsyncOAuthWebFlow

__all__ = ['depends', 'get_request', 'get_websocket', 'mount_oauth', 'mount_xrpc']

_CredentialsT = t.TypeVar('_CredentialsT')


def mount_xrpc(app: FastAPI, server: 'AsyncXrpcServer[t.Any]') -> None:
    """Serve the methods and the extra HTTP routes of a server in an application.

    Args:
        app: Application that is not started yet. It also runs the lifespans of the server, unless it is itself mounted
            into another application, which does not start it.
        server: Server with everything registered.
    """
    _starlette.mount_xrpc(app, server)
    app.add_exception_handler(_RefusedError, _answer_refusal)


def mount_oauth(app: FastAPI, login: 'AsyncOAuthWebFlow') -> None:
    """Serve the routes of a login in an application, with or without :func:`mount_xrpc`.

    Args:
        app: Application that is not started yet.
        login: Login with everything configured.
    """
    _starlette.mount_oauth(app, login)


def depends(auth: AnyAuth[_CredentialsT], *, lxm: str = '') -> _CredentialsT:
    """Authenticate callers of an ordinary route.

    Use it as a default value, which type checkers compare with the type of the parameter::

        @app.get('/me')
        async def me(user: ServiceCredentials = depends(auth, lxm='com.example.me')) -> str: ...

    ``Annotated[ServiceCredentials, depends(auth)]`` works too. In an application without :func:`mount_xrpc`
    the error is nested in ``detail``, as in other errors of FastAPI.

    Args:
        auth: Kind of authentication.
        lxm: Method that a service token must be issued for.
    """

    async def authenticate(connection: HTTPConnection) -> t.Any:
        try:
            return await authenticate_route_async(auth, build_request(connection.scope, ''), lxm)
        except XrpcServerError as e:
            raise _RefusedError(e) from e

    return t.cast('_CredentialsT', Depends(authenticate))


class _RefusedError(HTTPException):
    def __init__(self, error: XrpcServerError) -> None:
        detail = {'error': error.error, 'message': error.public_message}
        super().__init__(error.status, detail, dict(error.headers))
        self.response = refuse_route(error)


async def _answer_refusal(_: Request, error: Exception) -> 'Response':
    assert isinstance(error, _RefusedError)
    return _starlette.to_response(error.response)
