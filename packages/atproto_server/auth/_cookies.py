"""Signed cookies."""

import hashlib
import hmac
import json
import re
import time
import typing as t

from atproto_crypto.jwk import base64url_decode, base64url_encode

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcRequest, XrpcResponse

DEFAULT_COOKIE_NAME: t.Final = 'atproto-session'
DEFAULT_COOKIE_MAX_AGE: t.Final = 14 * 24 * 3600

_HOST_PREFIX: t.Final = '__Host-'
_NAME_REGEX: t.Final = re.compile(r'[A-Za-z0-9_-]+')
_MAX_VALUE_LEN: t.Final = 4096
_MIN_SECRET_LEN: t.Final = 32


class SignedCookie:
    """Settings of the cookie that keeps a user logged in. The browser can read its content but not change it.

    Args:
        secret: Secret of at least 32 characters, for example from ``secrets.token_urlsafe(32)``. Every process of
            the application needs the same one. To replace it, pass the new secret followed by the old one:
            the first signs, and all of them are accepted.
        name: Name of the cookie. Over HTTPS it gets the prefix ``__Host-``.
        max_age: Seconds after which the user has to log in again.

    Raises:
        :class:`ValueError`: A secret is too short, or the name is not made of letters, digits, ``-`` and ``_``.
    """

    def __init__(
        self,
        secret: t.Union[str, t.Sequence[str]],
        *,
        name: str = DEFAULT_COOKIE_NAME,
        max_age: int = DEFAULT_COOKIE_MAX_AGE,
    ) -> None:
        secrets = [secret] if isinstance(secret, str) else list(secret)
        if not secrets or any(len(value) < _MIN_SECRET_LEN for value in secrets):
            raise ValueError(f'A cookie secret needs at least {_MIN_SECRET_LEN} characters')
        if not _NAME_REGEX.fullmatch(name):
            raise ValueError('Invalid cookie name')

        self.name = name
        self.max_age = max_age
        self._keys = [value.encode('UTF-8') for value in secrets]

    def _sign(self, key: bytes, name: str, payload: str) -> str:
        return base64url_encode(hmac.new(key, f'{name}.{payload}'.encode(), hashlib.sha256).digest())

    def encode(self, name: str, content: t.Mapping[str, str], max_age: int) -> str:
        """Create a value that only the cookie of this name is accepted with."""
        data = json.dumps({**content, 'exp': int(time.time()) + max_age}, separators=(',', ':'))
        payload = base64url_encode(data.encode('UTF-8'))
        return f'{payload}.{self._sign(self._keys[0], name, payload)}'

    def decode(self, name: str, value: str) -> t.Optional[t.Dict[str, t.Any]]:
        """Get the content of a value, or :obj:`None` when it expired or was not made by :meth:`encode`."""
        payload, _, signature = value.partition('.')
        if len(value) > _MAX_VALUE_LEN or not value.isascii():
            return None

        if not any(hmac.compare_digest(self._sign(key, name, payload), signature) for key in self._keys):
            return None

        content: t.Dict[str, t.Any] = json.loads(base64url_decode(payload))
        return content if content['exp'] > time.time() else None


class BrowserCookie:
    """One cookie of the application.

    Args:
        cookie: Settings and keys.
        name: Name without the prefix.
        max_age: Seconds the cookie is valid for.
        is_secure: Whether the application is served over HTTPS.
    """

    def __init__(self, cookie: SignedCookie, name: str, max_age: int, *, is_secure: bool) -> None:
        self._cookie = cookie
        self._max_age = max_age
        self._attributes = f'Path=/; HttpOnly; SameSite=Lax{"; Secure" if is_secure else ""}'
        # browsers accept the prefix only together with `Secure`
        self.name = f'{_HOST_PREFIX}{name}' if is_secure else name

    def read(self, request: 'XrpcRequest') -> t.Optional[t.Dict[str, t.Any]]:
        """Get the content of the cookie, or :obj:`None` when there is no valid one."""
        for header in request.headers.get_all('cookie'):
            for pair in header.split(';'):
                name, _, value = pair.strip().partition('=')
                content = self._cookie.decode(self.name, value) if name == self.name else None
                if content is not None:
                    return content

        return None

    def write(self, response: 'XrpcResponse', content: t.Mapping[str, str]) -> None:
        value = self._cookie.encode(self.name, content, self._max_age)
        response.headers.add('set-cookie', f'{self.name}={value}; Max-Age={self._max_age}; {self._attributes}')

    def clear(self, response: 'XrpcResponse') -> None:
        response.headers.add('set-cookie', f'{self.name}=; Max-Age=0; {self._attributes}')
