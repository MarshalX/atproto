#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import base


class ModerationOptions(base.ModelBase):
    """Definition model for :obj:`internal.bsky.moderation.defs`. [NOTE: internal definition, should not be relied on by non-Bluesky services]."""

    include3p_blocks: te.Annotated[
        t.Optional[bool],
        Field(validation_alias='include3pBlocks', serialization_alias='include3pBlocks', alias_priority=2),
    ] = None  #: Include quoted posts even when the quoting and quoted authors block each other.
    include_takedowns: t.Optional[bool] = False  #: Include taken-down accounts and posts.

    py_type: t.Literal['internal.bsky.moderation.defs#moderationOptions'] = Field(
        default='internal.bsky.moderation.defs#moderationOptions', alias='$type', frozen=True
    )
