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
from atproto_client.models.app.bsky.feed.get_author_feed import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.getAuthorFeed`."""

    actor: string_formats.AtIdentifier  #: Actor.
    cursor: t.Optional[str] = None  #: Cursor.
    filter: t.Union[
        t.Literal[
            'posts_with_replies',
            'posts_and_replies_only',
            'posts_no_replies',
            'posts_with_media',
            'posts_and_author_threads',
            'posts_with_video',
        ],
        str,
    ] = 'posts_with_replies'  #: Combinations of post/repost types to include in response. The posts_and_replies_only filter includes authored top-level posts and replies, but excludes reposts.
    include_pins: bool = False  #: Include pins.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.


ErrorName: te.TypeAlias = t.Literal['BlockedActor', 'BlockedByActor']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.feed.getAuthorFeed',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('BlockedActor', 'BlockedByActor'),
)
