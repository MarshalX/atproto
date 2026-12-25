import re
import typing as t

MAX_HANDLE_LENGTH: t.Final = 253

_HANDLE_REGEX: t.Final = re.compile(
    r'([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
)


def is_handle(value: str) -> bool:
    return len(value) <= MAX_HANDLE_LENGTH and _HANDLE_REGEX.fullmatch(value) is not None
