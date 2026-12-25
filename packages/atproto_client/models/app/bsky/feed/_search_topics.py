#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, strict_lexicon
from atproto_client.models.app.bsky.feed.search_topics import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.searchTopics`."""

    limit: int = Field(default=10, ge=1, le=100)  #: Limit.
    q: te.Annotated[
        t.Optional[str], Field(max_length=1000), strict_lexicon.StringLength(max_bytes=1000, max_graphemes=100)
    ] = None  #: Search query prefix. If omitted, returns active topics.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.feed.searchTopics',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
