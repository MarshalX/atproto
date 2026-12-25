"""Error messages with text from lexicons, which strangers write."""

import typing as t

_MAX_REASONS: t.Final = 5

_MAX_REASON_LENGTH: t.Final = 300
_MAX_MESSAGE_LENGTH: t.Final = 2_000


def shorten(text: str, max_length: int = _MAX_MESSAGE_LENGTH) -> str:
    """Cut long text, and escape characters that would start a new line or control a terminal."""
    shown = text if len(text) <= max_length else f'{text[:max_length]}...'
    return ''.join(char if char.isprintable() else ascii(char)[1:-1] for char in shown)


def join_reasons(reasons: t.Sequence[str], separator: str) -> str:
    """Join the first reasons, and tell how many are left out."""
    shown = [shorten(reason, _MAX_REASON_LENGTH) for reason in reasons[:_MAX_REASONS]]
    if len(reasons) > _MAX_REASONS:
        shown.append(f'and {len(reasons) - _MAX_REASONS} more')

    return separator.join(shown)
