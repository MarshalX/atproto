#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import base, models_loader


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`network.bsky.jetstream.getBlock`."""

    block_index: int = Field(ge=0)  #: Zero-based block index within the segment. Must be < the segment's block_count.
    segment: str  #: The sealed segment filename, e.g. seg_000000002a.jss.


class ParamsDict(t.TypedDict):
    block_index: int  #: Zero-based block index within the segment. Must be < the segment's block_count.
    segment: str  #: The sealed segment filename, e.g. seg_000000002a.jss.


#: Response raw data type.
Response: te.TypeAlias = bytes


if t.TYPE_CHECKING:
    from atproto_client.models.network.bsky.jetstream._get_block import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
