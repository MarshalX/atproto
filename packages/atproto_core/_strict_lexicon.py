"""Opt-in to strict lexicon validation, shared by the types of all packages."""

import typing as t
from collections.abc import Mapping

if t.TYPE_CHECKING:
    from pydantic_core.core_schema import ValidationInfo

OPT_IN_KEY: t.Final = 'strict_lexicon'


def is_strict_lexicon(info: 'ValidationInfo') -> bool:
    """Whether the caller opted into strict lexicon validation through the validation context."""
    context: object = info.context
    # models are parsed far more often without the opt-in, so the common dict skips the ABC lookup
    if type(context) is dict or isinstance(context, Mapping):
        opted_in: object = context.get(OPT_IN_KEY)
        return bool(opted_in)

    return False
