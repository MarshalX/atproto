"""Authentication of administrators by a password."""

import base64
import hashlib
import hmac
import typing as t
from dataclasses import dataclass

import typing_extensions as te

from atproto_server.auth._authorization import get_credentials
from atproto_server.auth.base import AsyncAuth, Auth
from atproto_server.exceptions import AuthRequiredError

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcRequest

_CHALLENGE: t.Final = 'Basic realm="admin", charset="UTF-8"'


@dataclass(frozen=True)
class AdminCredentials:
    """Administrator.

    Attributes:
        username: Name that the administrator logged in with.
    """

    username: str


def _digest(value: bytes) -> bytes:
    # digests have one length, so comparing them does not reveal the length of the password
    return hashlib.sha256(value).digest()


class _AdminAuthBase:
    def __init__(self, password: str, username: str = 'admin') -> None:
        if not password:
            raise ValueError('`password` must not be empty')
        if not username or ':' in username:
            raise ValueError('`username` must not be empty or contain a colon')

        self._username = username
        self._digest = _digest(f'{username}:{password}'.encode())

    def _check(self, request: 'XrpcRequest') -> AdminCredentials:
        encoded = get_credentials(request, 'Basic', _CHALLENGE)
        try:
            credentials = base64.b64decode(encoded, validate=True)
        except ValueError as e:
            raise AuthRequiredError('Malformed credentials', www_authenticate=_CHALLENGE) from e

        if not hmac.compare_digest(_digest(credentials), self._digest):
            raise AuthRequiredError('Invalid username or password', www_authenticate=_CHALLENGE)

        return AdminCredentials(self._username)


class AdminAuth(_AdminAuthBase, Auth[AdminCredentials]):
    """Accepts one username and password, sent with HTTP Basic.

    Args:
        password: Password. Non-ASCII characters are compared as UTF-8.
        username: Username.

    Raises:
        :class:`ValueError`: The username or the password is not usable.
    """

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> AdminCredentials:
        return self._check(request)


class AsyncAdminAuth(_AdminAuthBase, AsyncAuth[AdminCredentials]):
    """Accepts one username and password, sent with HTTP Basic.

    Args:
        password: Password. Non-ASCII characters are compared as UTF-8.
        username: Username.

    Raises:
        :class:`ValueError`: The username or the password is not usable.
    """

    @te.override
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> AdminCredentials:
        return self._check(request)
