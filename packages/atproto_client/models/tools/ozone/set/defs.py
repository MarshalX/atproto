#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import base, strict_lexicon, string_formats


class Set(base.ModelBase):
    """Definition model for :obj:`tools.ozone.set.defs`."""

    name: te.Annotated[
        str, Field(min_length=3, max_length=128), strict_lexicon.StringLength(min_bytes=3, max_bytes=128)
    ]  #: Name.
    description: te.Annotated[
        t.Optional[str], Field(max_length=10240), strict_lexicon.StringLength(max_bytes=10240, max_graphemes=1024)
    ] = None  #: Description.

    py_type: t.Literal['tools.ozone.set.defs#set'] = Field(
        default='tools.ozone.set.defs#set', alias='$type', frozen=True
    )


class SetView(base.ModelBase):
    """Definition model for :obj:`tools.ozone.set.defs`."""

    created_at: string_formats.DateTime  #: Created at.
    name: te.Annotated[
        str, Field(min_length=3, max_length=128), strict_lexicon.StringLength(min_bytes=3, max_bytes=128)
    ]  #: Name.
    set_size: int  #: Set size.
    updated_at: string_formats.DateTime  #: Updated at.
    description: te.Annotated[
        t.Optional[str], Field(max_length=10240), strict_lexicon.StringLength(max_bytes=10240, max_graphemes=1024)
    ] = None  #: Description.

    py_type: t.Literal['tools.ozone.set.defs#setView'] = Field(
        default='tools.ozone.set.defs#setView', alias='$type', frozen=True
    )
