#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.convo.getUnreadCounts`."""

    include_group_chats: t.Optional[bool] = True  #: When false, group convos are excluded from the counts.


class ParamsDict(t.TypedDict):
    include_group_chats: te.NotRequired[t.Optional[bool]]  #: When false, group convos are excluded from the counts.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.getUnreadCounts`."""

    unread_accepted_convos: int  #: Number of unread, unlocked accepted convos. Counts convos with unread messages and unread join requests. Capped at 100, where 100 means more than 99.
    unread_request_convos: int  #: Number of unread, unlocked request convos. Includes convos with unread messages, but not with unread join request, since only the owner of a group has join requests to read, and the group would necessarily be accepted. Capped at 100, where 100 means more than 99.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._get_unread_counts import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
