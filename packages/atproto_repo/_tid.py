import secrets
import time
import typing as t

_ALPHABET: t.Final = '234567abcdefghijklmnopqrstuvwxyz'
_LENGTH: t.Final = 13
_CLOCK_ID_BITS: t.Final = 10
_MAX_VALUE: t.Final = 2**63 - 1

_CLOCK_ID: t.Final = secrets.randbelow(1 << _CLOCK_ID_BITS)


def _encode(value: int) -> str:
    return ''.join(_ALPHABET[value >> (5 * index) & 31] for index in reversed(range(_LENGTH)))


def _decode(tid: str) -> int:
    value = 0
    for char in tid:
        value = value << 5 | _ALPHABET.index(char)

    return value


def tid_time(tid: str) -> float:
    """Get the Unix time of a valid TID in seconds."""
    return (_decode(tid) >> _CLOCK_ID_BITS) / 1_000_000


def next_tid(after: t.Optional[str] = None) -> str:
    """Get a TID of the current time that is greater than `after`, even if the clock went back.

    Raises:
        :class:`ValueError`: If no TID is greater than `after`.
    """
    value = time.time_ns() // 1000 << _CLOCK_ID_BITS | _CLOCK_ID
    if after is not None:
        value = max(value, _decode(after) + (1 << _CLOCK_ID_BITS))
    if value > _MAX_VALUE:
        raise ValueError(f'No TID comes after {after}')

    return _encode(value)
