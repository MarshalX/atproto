import typing as t

from atproto_core import _safe_http
from atproto_core._safe_http import DEFAULT_TIMEOUT, MAX_RESPONSE_SIZE, HttpResponse, get_origin, is_safe_url

from atproto_oauth.exceptions import OAuthRequestError, UnsafeUrlError

__all__ = [
    'DEFAULT_TIMEOUT',
    'MAX_RESPONSE_SIZE',
    'AsyncHttpClient',
    'HttpClient',
    'HttpResponse',
    'ensure_safe_url',
    'get_origin',
    'is_safe_url',
]


def ensure_safe_url(url: str, allow_http: bool = False, allow_private_network: bool = False) -> None:
    """Raise unless :func:`is_safe_url`.

    Raises:
        :class:`atproto_oauth.exceptions.UnsafeUrlError`: The URL must not be requested.
    """
    if not is_safe_url(url, allow_http, allow_private_network):
        raise UnsafeUrlError(f'Refusing to request {url!r}')


class HttpClient(_safe_http.HttpClient):
    """HTTP client that raises the exceptions of this package."""

    request_error: t.ClassVar[t.Type[Exception]] = OAuthRequestError
    response_too_large_error: t.ClassVar[t.Type[Exception]] = OAuthRequestError
    unsafe_url_error: t.ClassVar[t.Type[Exception]] = UnsafeUrlError


class AsyncHttpClient(_safe_http.AsyncHttpClient):
    """Asynchronous counterpart of :class:`HttpClient`."""

    request_error: t.ClassVar[t.Type[Exception]] = OAuthRequestError
    response_too_large_error: t.ClassVar[t.Type[Exception]] = OAuthRequestError
    unsafe_url_error: t.ClassVar[t.Type[Exception]] = UnsafeUrlError
