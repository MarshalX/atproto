#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.convo.getMessages`."""

    convo_id: str  #: Convo id.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.


class ParamsDict(t.TypedDict):
    convo_id: str  #: Convo id.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.getMessages`."""

    messages: t.List[
        unknown_union.OpenUnion[
            t.Union[
                'models.ChatBskyConvoDefs.MessageView',
                'models.ChatBskyConvoDefs.DeletedMessageView',
                'models.ChatBskyConvoDefs.SystemMessageView',
            ]
        ]
    ]  #: Messages.
    cursor: t.Optional[str] = None  #: Cursor.
    related_profiles: t.Optional[t.List['models.ChatBskyActorDefs.ProfileViewBasic']] = (
        None  #: Set of all members who authored or reacted to the returned messages. Members referred to by system messages are also included.
    )

    def get_page_items(
        self,
    ) -> t.List[
        unknown_union.OpenUnion[
            t.Union[
                'models.ChatBskyConvoDefs.MessageView',
                'models.ChatBskyConvoDefs.DeletedMessageView',
                'models.ChatBskyConvoDefs.SystemMessageView',
            ]
        ]
    ]:
        """Get the items of this page."""
        return self.messages


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._get_messages import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
