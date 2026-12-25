#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from pydantic import Field

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.group.getJoinLinkPreviews`."""

    codes: t.List[str] = Field(min_length=1, max_length=50)  #: Codes.


class ParamsDict(t.TypedDict):
    codes: t.List[str]  #: Codes.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.group.getJoinLinkPreviews`."""

    join_link_previews: t.List[
        unknown_union.OpenUnion[
            t.Union[
                'models.ChatBskyGroupDefs.JoinLinkPreviewView',
                'models.ChatBskyGroupDefs.DisabledJoinLinkPreviewView',
                'models.ChatBskyGroupDefs.InvalidJoinLinkPreviewView',
            ]
        ]
    ]  #: Join link previews.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.group._get_join_link_previews import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
