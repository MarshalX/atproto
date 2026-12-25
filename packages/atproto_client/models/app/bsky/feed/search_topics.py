#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, strict_lexicon

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.searchTopics`."""

    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.
    q: te.Annotated[
        t.Optional[str], Field(max_length=1000), strict_lexicon.StringLength(max_bytes=1000, max_graphemes=100)
    ] = None  #: Search query prefix. If omitted, returns active topics.


class ParamsDict(t.TypedDict):
    limit: te.NotRequired[t.Optional[int]]  #: Limit.
    q: te.NotRequired[t.Optional[str]]  #: Search query prefix. If omitted, returns active topics.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.feed.searchTopics`."""

    topics: t.List['models.AppBskyFeedSearchTopics.TopicView']  #: Topics.


class TopicView(base.ModelBase):
    """Definition model for :obj:`app.bsky.feed.searchTopics`."""

    post_count: int = Field(ge=0)  #: The total number of indexed posts that declared this topic.
    post_count_window: int = Field(
        ge=0
    )  #: The number of posts that declared this topic within the recent count window.
    value: te.Annotated[
        str, Field(min_length=1, max_length=1000), strict_lexicon.StringLength(max_bytes=1000, max_graphemes=100)
    ]  #: The display value of the topic.

    py_type: t.Literal['app.bsky.feed.searchTopics#topicView'] = Field(
        default='app.bsky.feed.searchTopics#topicView', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.feed._search_topics import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
