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


class Data(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.feed.getPosts`."""

    uris: t.List[string_formats.AtUri] = Field(max_length=200)  #: Uris.
    moderation_options: t.Optional['models.InternalBskyModerationDefs.ModerationOptions'] = None  #: Moderation options.


class DataDict(t.TypedDict):
    uris: t.List[string_formats.AtUri]  #: Uris.
    moderation_options: te.NotRequired[
        t.Optional['models.InternalBskyModerationDefs.ModerationOptions']
    ]  #: Moderation options.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`internal.bsky.feed.getPosts`."""

    posts: t.List['models.AppBskyFeedDefs.PostView']  #: Posts.


if t.TYPE_CHECKING:
    from atproto_client.models.internal.bsky.feed._get_posts import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
