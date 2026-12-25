"""Authentication by bearer tokens that the application checks."""

import inspect
import typing as t

import typing_extensions as te

from atproto_server._calls import is_async_callable
from atproto_server.auth._authorization import bearer_error, get_bearer_token
from atproto_server.auth.base import AsyncAuth, Auth, CredentialsT

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcRequest


def _get_token(request: 'XrpcRequest') -> str:
    token = get_bearer_token(request)
    if not token:
        raise bearer_error('Invalid token', 'InvalidToken')

    return token


def _ensure_accepted(credentials: t.Optional[CredentialsT]) -> CredentialsT:
    if credentials is None:
        raise bearer_error('Invalid token', 'InvalidToken')

    return credentials


class BearerAuth(Auth[CredentialsT]):
    """Accepts the bearer tokens that a callback accepts.

    Args:
        callback: Gets a token and returns credentials, or :obj:`None` to refuse it.
            Compare secrets with :func:`hmac.compare_digest`.

    Raises:
        :class:`TypeError`: The callback is asynchronous.
    """

    def __init__(self, callback: t.Callable[[str], t.Optional[CredentialsT]]) -> None:
        if is_async_callable(callback):
            raise TypeError('Callback must not be asynchronous')

        self._callback = callback

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT:
        credentials = self._callback(_get_token(request))
        if inspect.isawaitable(credentials):
            raise TypeError('Callback must not be asynchronous')

        return _ensure_accepted(credentials)


class AsyncBearerAuth(AsyncAuth[CredentialsT]):
    """Accepts the bearer tokens that a callback accepts.

    Args:
        callback: Gets a token and returns credentials, or :obj:`None` to refuse it.
            Compare secrets with :func:`hmac.compare_digest`.
    """

    def __init__(self, callback: t.Callable[[str], t.Awaitable[t.Optional[CredentialsT]]]) -> None:
        self._callback = callback

    @te.override
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT:
        return _ensure_accepted(await self._callback(_get_token(request)))
