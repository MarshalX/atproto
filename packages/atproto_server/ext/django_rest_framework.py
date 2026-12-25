"""Authentication for views of Django REST Framework."""

import json
import typing as t

import typing_extensions as te

from atproto_server.auth.base import Auth
from atproto_server.exceptions import MissingCredentialsError, XrpcServerError
from atproto_server.ext._http import authenticate_route, missing_framework, refuse_route
from atproto_server.ext.django import build_request

try:
    from rest_framework.authentication import BaseAuthentication
    from rest_framework.exceptions import APIException
    from rest_framework.request import Request
except ImportError as e:
    raise missing_framework('djangorestframework') from e

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcResponse

_CredentialsT = t.TypeVar('_CredentialsT')


def authentication(
    auth: Auth[t.Optional[_CredentialsT]], *, get_user: t.Callable[[_CredentialsT], object], lxm: str = ''
) -> t.Type[BaseAuthentication]:
    """Create a class for ``authentication_classes``. The view finds the credentials in ``request.auth``.

    A request without credentials stays anonymous, so that other classes can try and permissions decide. This is also
    what ``auth.optional()`` does here.

    Args:
        auth: Kind of authentication.
        get_user: Finds ``request.user`` for the credentials. Permissions and throttles of the framework look at it.
        lxm: Method that a service token must be issued for.
    """

    class Authentication(BaseAuthentication):
        @te.override
        def authenticate(self, request: Request) -> t.Optional[t.Tuple[t.Any, t.Any]]:
            try:
                credentials = authenticate_route(auth, build_request(request._request), lxm)
            except MissingCredentialsError:
                return None
            except XrpcServerError as e:
                raise _RefusalError(refuse_route(e)) from e

            return None if credentials is None else (get_user(credentials), credentials)

        @te.override
        def authenticate_header(self, request: Request) -> t.Optional[str]:
            try:
                authenticate_route(auth, build_request(request._request), lxm)
            except XrpcServerError as e:
                return refuse_route(e).headers.get('www-authenticate')

            return None

    return Authentication


class _RefusalError(APIException):
    def __init__(self, response: 'XrpcResponse') -> None:
        super().__init__(json.loads(t.cast('bytes', response.body)))
        self.status_code = response.status
        self.auth_header = response.headers.get('www-authenticate')
