"""Authentication of requests."""

import abc
import copy
import inspect
import typing as t

import typing_extensions as te
from atproto_core._effects import Call, Flow, run_flow, run_flow_async

from atproto_server._calls import call_application
from atproto_server.exceptions import (
    AuthRequiredError,
    ForbiddenError,
    InvalidTokenError,
    MissingCredentialsError,
    XrpcServerError,
)

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcRequest

CredentialsT = t.TypeVar('CredentialsT')
CredentialsT_co = t.TypeVar('CredentialsT_co', covariant=True)
FirstT = t.TypeVar('FirstT')
SecondT = t.TypeVar('SecondT')
ThirdT = t.TypeVar('ThirdT')


class Auth(abc.ABC, t.Generic[CredentialsT_co]):
    """Authentication of callers in a synchronous server."""

    @abc.abstractmethod
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT_co:
        """Check the credentials of a request.

        Args:
            request: Request to check. Its body is not available.
            nsid: Method that is called.
            params: Validated parameters of the method.

        Returns:
            Credentials for ``ctx.auth``.

        Raises:
            :class:`MissingCredentialsError`: The request carries no credentials.
            :class:`AuthRequiredError`: The credentials are not acceptable.
            :class:`ForbiddenError`: The caller is known but not allowed.
        """

    def optional(self) -> 'Auth[t.Optional[CredentialsT_co]]':
        """Let requests without credentials through as :obj:`None`. Unacceptable credentials still fail."""
        return _OptionalAuth(self)

    def require(self, predicate: t.Callable[[CredentialsT_co], bool]) -> 'Auth[CredentialsT_co]':
        """Refuse callers for whom the predicate is false."""
        return _RequireAuth(self, predicate)


class AsyncAuth(abc.ABC, t.Generic[CredentialsT_co]):
    """Authentication of callers in an asynchronous server."""

    @abc.abstractmethod
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT_co:
        """Check the credentials of a request.

        Args:
            request: Request to check. Its body is not available.
            nsid: Method that is called.
            params: Validated parameters of the method.

        Returns:
            Credentials for ``ctx.auth``.

        Raises:
            :class:`MissingCredentialsError`: The request carries no credentials.
            :class:`AuthRequiredError`: The credentials are not acceptable.
            :class:`ForbiddenError`: The caller is known but not allowed.
        """

    def optional(self) -> 'AsyncAuth[t.Optional[CredentialsT_co]]':
        """Let requests without credentials through as :obj:`None`. Unacceptable credentials still fail."""
        return _AsyncOptionalAuth(self)

    def require(
        self, predicate: t.Callable[[CredentialsT_co], t.Union[bool, t.Awaitable[bool]]]
    ) -> 'AsyncAuth[CredentialsT_co]':
        """Refuse callers for whom the predicate is false."""
        return _AsyncRequireAuth(self, predicate)


AnyAuth: te.TypeAlias = t.Union[Auth[CredentialsT], AsyncAuth[CredentialsT]]


def authenticate_flow(
    auth: AnyAuth[CredentialsT], request: 'XrpcRequest', nsid: str, params: object
) -> Flow[CredentialsT]:
    try:
        credentials: CredentialsT = yield Call(
            auth.authenticate, (request, nsid, params), blocking=isinstance(auth, Auth)
        )
    except InvalidTokenError as e:
        raise AuthRequiredError('Invalid token', error='InvalidToken') from e

    return credentials


def _optional_flow(
    auth: AnyAuth[CredentialsT], request: 'XrpcRequest', nsid: str, params: object
) -> Flow[t.Optional[CredentialsT]]:
    try:
        return (yield from authenticate_flow(auth, request, nsid, params))
    except MissingCredentialsError:
        return None


def _require_flow(
    auth: AnyAuth[CredentialsT],
    predicate: t.Callable[[CredentialsT], t.Union[bool, t.Awaitable[bool]]],
    request: 'XrpcRequest',
    nsid: str,
    params: object,
) -> Flow[CredentialsT]:
    credentials = yield from authenticate_flow(auth, request, nsid, params)
    is_allowed: bool = yield from call_application(predicate, credentials)
    if not is_allowed:
        raise ForbiddenError

    return credentials


def _any_of_flow(
    auths: t.Sequence[AnyAuth[CredentialsT]], request: 'XrpcRequest', nsid: str, params: object
) -> Flow[CredentialsT]:
    refusal: XrpcServerError = MissingCredentialsError()

    for auth in auths:
        try:
            return (yield from authenticate_flow(auth, request, nsid, params))
        except (AuthRequiredError, ForbiddenError) as e:
            if isinstance(refusal, MissingCredentialsError):
                refusal = e

    raise refusal


class _OptionalAuth(Auth[t.Optional[CredentialsT]]):
    def __init__(self, auth: Auth[CredentialsT]) -> None:
        self._auth = auth

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> t.Optional[CredentialsT]:
        return run_flow(_optional_flow(self._auth, request, nsid, params))


class _AsyncOptionalAuth(AsyncAuth[t.Optional[CredentialsT]]):
    def __init__(self, auth: AsyncAuth[CredentialsT]) -> None:
        self._auth = auth

    @te.override
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> t.Optional[CredentialsT]:
        return await run_flow_async(_optional_flow(self._auth, request, nsid, params))


class _RequireAuth(Auth[CredentialsT]):
    def __init__(self, auth: Auth[CredentialsT], predicate: t.Callable[[CredentialsT], bool]) -> None:
        if inspect.iscoroutinefunction(predicate):
            raise TypeError('Predicate must not be asynchronous')

        self._auth = auth
        self._predicate = predicate

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT:
        return run_flow(_require_flow(self._auth, self._predicate, request, nsid, params))


class _AsyncRequireAuth(AsyncAuth[CredentialsT]):
    def __init__(
        self,
        auth: AsyncAuth[CredentialsT],
        predicate: t.Callable[[CredentialsT], t.Union[bool, t.Awaitable[bool]]],
    ) -> None:
        self._auth = auth
        self._predicate = predicate

    @te.override
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT:
        return await run_flow_async(_require_flow(self._auth, self._predicate, request, nsid, params))


class _AnyOfAuth(Auth[CredentialsT]):
    def __init__(self, auths: t.Sequence[Auth[CredentialsT]]) -> None:
        self._auths = auths

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT:
        return run_flow(_any_of_flow(self._auths, request, nsid, params))


class _AsyncAnyOfAuth(AsyncAuth[CredentialsT]):
    def __init__(self, auths: t.Sequence[AsyncAuth[CredentialsT]]) -> None:
        self._auths = auths

    @te.override
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> CredentialsT:
        return await run_flow_async(_any_of_flow(self._auths, request, nsid, params))


@t.overload
def any_of(first: Auth[FirstT], second: Auth[SecondT], /) -> Auth[t.Union[FirstT, SecondT]]: ...


@t.overload
def any_of(
    first: Auth[FirstT], second: Auth[SecondT], third: Auth[ThirdT], /
) -> Auth[t.Union[FirstT, SecondT, ThirdT]]: ...


@t.overload
def any_of(first: AsyncAuth[FirstT], second: AsyncAuth[SecondT], /) -> AsyncAuth[t.Union[FirstT, SecondT]]: ...


@t.overload
def any_of(
    first: AsyncAuth[FirstT], second: AsyncAuth[SecondT], third: AsyncAuth[ThirdT], /
) -> AsyncAuth[t.Union[FirstT, SecondT, ThirdT]]: ...


def any_of(*auths: t.Any) -> t.Any:
    """Accept credentials of any of the given kinds. They are tried in order.

    When all of them fail, the error is of the first kind whose credentials the request carries.

    Args:
        auths: Kinds of authentication, all synchronous or all asynchronous.
    """
    if all(isinstance(auth, Auth) for auth in auths):
        return _AnyOfAuth(auths)
    if all(isinstance(auth, AsyncAuth) for auth in auths):
        return _AsyncAnyOfAuth(auths)

    raise TypeError('Synchronous and asynchronous authentication cannot be mixed')


def map_auth(auth: AnyAuth[t.Any], function: t.Callable[[AnyAuth[t.Any]], AnyAuth[t.Any]]) -> AnyAuth[t.Any]:
    """Apply a function to every kind of authentication that a combination consists of.

    Args:
        auth: Authentication, possibly made by :meth:`Auth.optional`, :meth:`Auth.require` or :func:`any_of`.
        function: Returns the replacement.

    Returns:
        The same combination of the replacements.
    """
    if isinstance(auth, (_AnyOfAuth, _AsyncAnyOfAuth)):
        combine: t.Callable[..., AnyAuth[t.Any]] = any_of
        return combine(*(map_auth(inner, function) for inner in auth._auths))
    if isinstance(auth, (_OptionalAuth, _AsyncOptionalAuth, _RequireAuth, _AsyncRequireAuth)):
        combination: t.Any = copy.copy(auth)
        combination._auth = map_auth(auth._auth, function)
        return t.cast('AnyAuth[t.Any]', combination)

    return function(auth)


class _NoAuth(Auth[None]):
    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> None:
        return None


#: Serves a method without authentication in a router that has a default one.
NO_AUTH: t.Final[Auth[None]] = _NoAuth()
