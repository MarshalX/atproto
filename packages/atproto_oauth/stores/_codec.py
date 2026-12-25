import json
import typing as t

import typing_extensions as te

from atproto_oauth.models import OAuthSessionData, OAuthStateData


class UnreadableDataError(ValueError):
    """A stored value is damaged or encrypted with another key."""


class Cipher(te.Protocol):
    """Encryption of stored values. ``Fernet`` and ``MultiFernet`` of ``cryptography`` can be used as they are."""

    def encrypt(self, data: bytes, /) -> bytes:
        """Return the data encrypted and protected against changes."""
        ...

    def decrypt(self, token: bytes, /) -> bytes:
        """Return the encrypted data. Must raise when it was changed or encrypted with another key."""
        ...


class Codec:
    """Conversion of sessions and authorization requests to bytes and back."""

    def __init__(self, cipher: t.Optional[Cipher]) -> None:
        self._cipher = cipher

    def encode(self, value: t.Union[OAuthSessionData, OAuthStateData]) -> bytes:
        data = json.dumps(value.to_dict()).encode('UTF-8')
        return data if self._cipher is None else self._cipher.encrypt(data)

    def decode(self, stored: t.Union[bytes, str]) -> t.Dict[str, t.Any]:
        """Restore what ``to_dict()`` returned.

        Raises:
            :class:`UnreadableDataError`: The value is damaged or encrypted with another key.
        """
        data = stored.encode('UTF-8') if isinstance(stored, str) else stored
        try:
            value: t.Any = json.loads(data if self._cipher is None else self._cipher.decrypt(data))
        except Exception as e:
            raise UnreadableDataError('Stored OAuth data can not be read. Was the encryption key changed?') from e

        if not isinstance(value, dict):
            raise UnreadableDataError('Stored OAuth data is not a JSON object')

        return t.cast('t.Dict[str, t.Any]', value)

    def is_session(self, stored: t.Union[bytes, str], expected: OAuthSessionData) -> bool:
        """Whether the stored value is the expected session."""
        try:
            return OAuthSessionData.from_dict(self.decode(stored)) == expected
        except ValueError:
            return False
