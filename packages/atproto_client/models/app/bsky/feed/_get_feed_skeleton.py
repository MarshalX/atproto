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
from atproto_client.models.app.bsky.feed.get_feed_skeleton import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.getFeedSkeleton`."""

    feed: string_formats.AtUri  #: Reference to feed generator record describing the specific feed being requested.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.


ErrorName: te.TypeAlias = t.Literal['UnknownFeed']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.feed.getFeedSkeleton',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('UnknownFeed',),
)
