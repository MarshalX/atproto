#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client import models  # noqa: TC001
from atproto_client.models import base, string_formats
from atproto_client.models.internal.bsky.feed.get_author_feed import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.feed.getAuthorFeed`."""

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
    limit: int = Field(default=50, ge=1, le=200)  #: Limit.
    moderation_options: t.Optional['models.InternalBskyModerationDefs.ModerationOptions'] = None  #: Moderation options.


ErrorName: te.TypeAlias = t.Literal['BlockedActor', 'BlockedByActor']


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='internal.bsky.feed.getAuthorFeed',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=('BlockedActor', 'BlockedByActor'),
)
