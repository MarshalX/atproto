import base64
import binascii
import re
import typing as t

_BASE64URL_REGEX: t.Final = re.compile(rb'[A-Za-z0-9_-]*={0,2}')


def force_bytes(value: t.Union[bytes, str]) -> bytes:
    if isinstance(value, str):
        return value.encode('UTF-8')

    return value


def base64url_decode(input_data: t.Union[bytes, str]) -> bytes:
    """Decode base64url with or without padding.

    Raises:
        binascii.Error: If the data is not base64url.
    """
    input_bytes = force_bytes(input_data)
    if not _BASE64URL_REGEX.fullmatch(input_bytes):
        raise binascii.Error('Not a base64url string')

    rem = len(input_bytes) % 4

    if rem > 0:
        input_bytes += b'=' * (4 - rem)

    return base64.urlsafe_b64decode(input_bytes)


def base64url_encode(input_data: bytes) -> bytes:
    return base64.urlsafe_b64encode(input_data).replace(b'=', b'')
