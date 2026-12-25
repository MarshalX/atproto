import typing as t

import typing_extensions as te
from atproto_core.exceptions import AtProtocolError


class InvalidTokenError(AtProtocolError):
    """A service auth token can not be accepted. Base of all errors of a token."""


class TokenDecodeError(InvalidTokenError):
    """The token is malformed."""


class TokenInvalidSignatureError(TokenDecodeError):
    """The signature does not match, even with a freshly resolved key."""


class TokenInvalidAlgorithmError(TokenInvalidSignatureError):
    """``alg`` is missing, unsupported or does not match the signing key."""


class TokenInvalidIssuerError(TokenDecodeError):
    """``iss`` is missing or is not a DID."""


class TokenInvalidTypeError(InvalidTokenError):
    """``typ`` says that this is an OAuth token or a DPoP proof."""


class TokenInvalidMethodError(InvalidTokenError):
    """``lxm`` is missing or names another method."""


class TokenMissingExpirationError(InvalidTokenError):
    """``exp`` is missing."""


class TokenLifetimeTooLongError(InvalidTokenError):
    """The token is valid for longer than ``max_age`` allows."""


class TokenInvalidAudienceError(InvalidTokenError):
    """``aud`` is not this service."""


class TokenExpiredSignatureError(InvalidTokenError):
    """``exp`` is in the past."""


class TokenInvalidIssuedAtError(InvalidTokenError):
    """Kept for code that catches it. An ``iat`` in the future raises :class:`TokenImmatureSignatureError`."""


class TokenImmatureSignatureError(InvalidTokenError):
    """``iat`` or ``nbf`` is in the future."""


class XrpcServerError(AtProtocolError):
    """Error that a method answers with.

    The message is sent to the client only when the status is below 500. Details of a server error go to the log
    and to ``on_error``.

    Args:
        message: Description of the error.
        error: Name of the error, such as one that the lexicon declares.
        status: HTTP status code.
        headers: Extra response headers.
    """

    default_status: t.ClassVar[int] = 500
    default_error: t.ClassVar[str] = 'InternalServerError'
    default_message: t.ClassVar[str] = 'Internal Server Error'

    def __init__(
        self,
        message: t.Optional[str] = None,
        *,
        error: t.Optional[str] = None,
        status: t.Optional[int] = None,
        headers: t.Optional[t.Mapping[str, str]] = None,
    ) -> None:
        self.message = message or self.default_message
        self.error = error or self.default_error
        self.status = status or self.default_status
        self.headers: t.Dict[str, str] = dict(headers or {})
        super().__init__(self.message)

    @property
    def public_message(self) -> str:
        """Message that is safe to send to the client."""
        return self.message if self.status < 500 else self.default_message


class InvalidRequestError(XrpcServerError):
    """The request is wrong, and the same one will not succeed later."""

    default_status = 400
    default_error = 'InvalidRequest'
    default_message = 'Invalid request'


class AuthRequiredError(XrpcServerError):
    """The request has no acceptable credentials.

    Args:
        message: Description of the error.
        error: Name of the error.
        www_authenticate: Challenge for the ``WWW-Authenticate`` header.
        headers: Extra response headers.
    """

    default_status = 401
    default_error = 'AuthenticationRequired'
    default_message = 'Authentication required'

    def __init__(
        self,
        message: t.Optional[str] = None,
        *,
        error: t.Optional[str] = None,
        www_authenticate: str = 'Bearer',
        headers: t.Optional[t.Mapping[str, str]] = None,
    ) -> None:
        super().__init__(message, error=error, headers={'www-authenticate': www_authenticate, **(headers or {})})


class MissingCredentialsError(AuthRequiredError):
    """The request carries no credentials at all, as opposed to unacceptable ones."""


class ForbiddenError(XrpcServerError):
    """The caller is known, but may not do this."""

    default_status = 403
    default_error = 'Forbidden'
    default_message = 'Forbidden'


class NotFoundError(XrpcServerError):
    """The requested thing does not exist."""

    default_status = 404
    default_error = 'NotFound'
    default_message = 'Not found'


class PayloadTooLargeError(XrpcServerError):
    """The request body is over the limit."""

    default_status = 413
    default_error = 'PayloadTooLarge'
    default_message = 'Request body is too large'


class RateLimitedError(XrpcServerError):
    """The client sent too many requests.

    Args:
        message: Description of the error.
        error: Name of the error.
        limit: Number of requests that the window allows.
        remaining: Number of requests left in the window.
        reset_at: Unix time in seconds at which the window resets.
        policy: Policy behind the limit, such as ``100;w=300``.
        retry_after: Seconds to wait before the next request.
    """

    default_status = 429
    default_error = 'RateLimitExceeded'
    default_message = 'Rate limit exceeded'

    def __init__(
        self,
        message: t.Optional[str] = None,
        *,
        error: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        remaining: t.Optional[int] = None,
        reset_at: t.Optional[int] = None,
        policy: t.Optional[str] = None,
        retry_after: t.Optional[int] = None,
    ) -> None:
        values = {
            'ratelimit-limit': limit,
            'ratelimit-remaining': remaining,
            'ratelimit-reset': reset_at,
            'ratelimit-policy': policy,
            'retry-after': retry_after,
        }
        super().__init__(
            message, error=error, headers={name: str(value) for name, value in values.items() if value is not None}
        )


class HandlerTimeoutError(XrpcServerError):
    """The handler did not finish within ``Limits.handler_timeout``."""

    default_status = 504
    default_error = 'UpstreamTimeout'
    default_message = 'Method took too long'


class UpstreamError(XrpcServerError):
    """Another service that the method depends on failed."""

    default_status = 502
    default_error = 'UpstreamFailure'
    default_message = 'Upstream Failure'


class MethodNotImplementedError(XrpcServerError):
    """The server has no such method."""

    default_status = 501
    default_error = 'MethodNotImplemented'
    default_message = 'Method Not Implemented'

    @property
    @te.override
    def public_message(self) -> str:
        return self.message


class ConsumerTooSlowError(XrpcServerError):
    """The client of a subscription does not read messages fast enough."""

    default_status = 400
    default_error = 'ConsumerTooSlow'
    default_message = 'Stream consumer is too slow'
