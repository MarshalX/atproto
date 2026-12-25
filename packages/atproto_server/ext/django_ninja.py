"""Authentication for operations of Django Ninja."""

import typing as t
from http import HTTPStatus

from atproto_server.auth.base import AnyAuth, AsyncAuth, Auth
from atproto_server.exceptions import MissingCredentialsError, XrpcServerError
from atproto_server.ext._http import (
    authenticate_route,
    authenticate_route_async,
    missing_framework,
    refuse_route,
)
from atproto_server.ext.django import build_request, to_response

try:
    from django.http import HttpRequest, HttpResponse
    from ninja import NinjaAPI
    from ninja.errors import AuthenticationError, HttpError
except ImportError as e:
    raise missing_framework('django-ninja') from e

_CredentialsT = t.TypeVar('_CredentialsT')

_CHALLENGE_ATTRIBUTE: t.Final = '_atproto_challenge'


@t.overload
def authentication(auth: Auth[_CredentialsT], *, lxm: str = '') -> t.Callable[[HttpRequest], _CredentialsT]: ...


@t.overload
def authentication(
    auth: AsyncAuth[_CredentialsT], *, lxm: str = ''
) -> t.Callable[[HttpRequest], t.Coroutine[t.Any, t.Any, _CredentialsT]]: ...


def authentication(auth: AnyAuth[t.Any], *, lxm: str = '') -> t.Callable[[HttpRequest], t.Any]:
    """Create a function for ``auth=`` of an operation, a router or an API. ``request.auth`` has the credentials.

    A request without credentials is left to the next function of the list, and Ninja refuses it when there is none.
    So ``auth.optional()`` does not work here. See also :func:`add_error_handlers`.

    Args:
        auth: Kind of authentication. An asynchronous one needs asynchronous operations.
        lxm: Method that a service token must be issued for.
    """

    def authenticate(request: HttpRequest) -> t.Any:
        try:
            return authenticate_route(t.cast('Auth[t.Any]', auth), build_request(request), lxm)
        except MissingCredentialsError as e:
            _keep_challenge(request, e)
            return None
        except XrpcServerError as e:
            raise _RefusedError(e) from e

    async def authenticate_async(request: HttpRequest) -> t.Any:
        try:
            return await authenticate_route_async(auth, build_request(request), lxm)
        except MissingCredentialsError as e:
            _keep_challenge(request, e)
            return None
        except XrpcServerError as e:
            raise _RefusedError(e) from e

    return authenticate_async if isinstance(auth, AsyncAuth) else authenticate


def add_error_handlers(api: NinjaAPI) -> None:
    """Make refusals of an API carry ``WWW-Authenticate`` and the JSON error of XRPC.

    Errors of Ninja have no headers, so without this a refusal has only the status and the message.

    Args:
        api: API with operations that use :func:`authentication`.
    """

    def answer_refusal(request: HttpRequest, error: t.Any) -> HttpResponse:
        return to_response(build_request(request), refuse_route(error.reason))

    def answer_missing_credentials(request: HttpRequest, error: t.Any) -> HttpResponse:
        reason: t.Optional[XrpcServerError] = getattr(request, _CHALLENGE_ATTRIBUTE, None)
        if reason is None:
            return api.create_response(request, {'detail': 'Unauthorized'}, status=HTTPStatus.UNAUTHORIZED)

        return to_response(build_request(request), refuse_route(reason))

    api.add_exception_handler(_RefusedError, answer_refusal)
    api.add_exception_handler(AuthenticationError, answer_missing_credentials)


class _RefusedError(HttpError):
    def __init__(self, reason: XrpcServerError) -> None:
        super().__init__(reason.status, reason.public_message)
        self.reason = reason


def _keep_challenge(request: HttpRequest, error: XrpcServerError) -> None:
    if not hasattr(request, _CHALLENGE_ATTRIBUTE):
        setattr(request, _CHALLENGE_ATTRIBUTE, error)
