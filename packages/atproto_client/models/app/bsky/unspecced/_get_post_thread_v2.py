#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, string_formats
from atproto_client.models.app.bsky.unspecced.get_post_thread_v2 import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getPostThreadV2`."""

    anchor: string_formats.AtUri  #: Reference (AT-URI) to post record. This is the anchor post, and the thread will be built around it. It can be any post in the tree, not necessarily a root post.
    above: bool = True  #: Whether to include parents above the anchor.
    below: int = Field(default=6, ge=0, le=20)  #: How many levels of replies to include below the anchor.
    branching_factor: int = Field(
        default=10, ge=0, le=100
    )  #: Maximum of replies to include at each level of the thread, except for the direct replies to the anchor, which are (NOTE: currently, during unspecced phase) all returned (NOTE: later they might be paginated).
    sort: t.Union[t.Literal['newest', 'oldest', 'top'], str] = 'oldest'  #: Sorting for the thread replies.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.getPostThreadV2',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
