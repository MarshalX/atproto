#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.getAuthorFeed`."""

    actor: string_formats.AtIdentifier  #: Actor.
    cursor: t.Optional[str] = None  #: Cursor.
    filter: t.Optional[
        t.Union[
            t.Literal[
                'posts_with_replies',
                'posts_and_replies_only',
                'posts_no_replies',
                'posts_with_media',
                'posts_and_author_threads',
                'posts_with_video',
            ],
            str,
        ]
    ] = 'posts_with_replies'  #: Combinations of post/repost types to include in response. The posts_and_replies_only filter includes authored top-level posts and replies, but excludes reposts.
    include_pins: t.Optional[bool] = False  #: Include pins.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.


class ParamsDict(t.TypedDict):
    actor: string_formats.AtIdentifier  #: Actor.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    filter: te.NotRequired[
        t.Optional[
            t.Union[
                t.Literal[
                    'posts_with_replies',
                    'posts_and_replies_only',
                    'posts_no_replies',
                    'posts_with_media',
                    'posts_and_author_threads',
                    'posts_with_video',
                ],
                str,
            ]
        ]
    ]  #: Combinations of post/repost types to include in response. The posts_and_replies_only filter includes authored top-level posts and replies, but excludes reposts.
    include_pins: te.NotRequired[t.Optional[bool]]  #: Include pins.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.feed.getAuthorFeed`."""

    feed: t.List['models.AppBskyFeedDefs.FeedViewPost']  #: Feed.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(self) -> t.List['models.AppBskyFeedDefs.FeedViewPost']:
        """Get the items of this page."""
        return self.feed


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.feed._get_author_feed import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
