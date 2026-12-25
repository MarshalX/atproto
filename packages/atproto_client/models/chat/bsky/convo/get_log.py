#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.convo.getLog`."""

    cursor: t.Optional[str] = None  #: Cursor.


class ParamsDict(t.TypedDict):
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.getLog`."""

    logs: t.List[
        unknown_union.OpenUnion[
            t.Union[
                'models.ChatBskyConvoDefs.LogBeginConvo',
                'models.ChatBskyConvoDefs.LogAcceptConvo',
                'models.ChatBskyConvoDefs.LogLeaveConvo',
                'models.ChatBskyConvoDefs.LogMuteConvo',
                'models.ChatBskyConvoDefs.LogUnmuteConvo',
                'models.ChatBskyConvoDefs.LogCreateMessage',
                'models.ChatBskyConvoDefs.LogDeleteMessage',
                'models.ChatBskyConvoDefs.LogReadMessage',
                'models.ChatBskyConvoDefs.LogAddReaction',
                'models.ChatBskyConvoDefs.LogRemoveReaction',
                'models.ChatBskyConvoDefs.LogReadConvo',
                'models.ChatBskyConvoDefs.LogAddMember',
                'models.ChatBskyConvoDefs.LogRemoveMember',
                'models.ChatBskyConvoDefs.LogMemberJoin',
                'models.ChatBskyConvoDefs.LogMemberLeave',
                'models.ChatBskyConvoDefs.LogLockConvo',
                'models.ChatBskyConvoDefs.LogUnlockConvo',
                'models.ChatBskyConvoDefs.LogLockConvoPermanently',
                'models.ChatBskyConvoDefs.LogEditGroup',
                'models.ChatBskyConvoDefs.LogCreateJoinLink',
                'models.ChatBskyConvoDefs.LogEditJoinLink',
                'models.ChatBskyConvoDefs.LogEnableJoinLink',
                'models.ChatBskyConvoDefs.LogDisableJoinLink',
                'models.ChatBskyConvoDefs.LogIncomingJoinRequest',
                'models.ChatBskyConvoDefs.LogApproveJoinRequest',
                'models.ChatBskyConvoDefs.LogRejectJoinRequest',
                'models.ChatBskyConvoDefs.LogOutgoingJoinRequest',
                'models.ChatBskyConvoDefs.LogWithdrawIncomingJoinRequest',
                'models.ChatBskyConvoDefs.LogWithdrawOutgoingJoinRequest',
                'models.ChatBskyConvoDefs.LogReadJoinRequests',
            ]
        ]
    ]  #: Logs.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(
        self,
    ) -> t.List[
        unknown_union.OpenUnion[
            t.Union[
                'models.ChatBskyConvoDefs.LogBeginConvo',
                'models.ChatBskyConvoDefs.LogAcceptConvo',
                'models.ChatBskyConvoDefs.LogLeaveConvo',
                'models.ChatBskyConvoDefs.LogMuteConvo',
                'models.ChatBskyConvoDefs.LogUnmuteConvo',
                'models.ChatBskyConvoDefs.LogCreateMessage',
                'models.ChatBskyConvoDefs.LogDeleteMessage',
                'models.ChatBskyConvoDefs.LogReadMessage',
                'models.ChatBskyConvoDefs.LogAddReaction',
                'models.ChatBskyConvoDefs.LogRemoveReaction',
                'models.ChatBskyConvoDefs.LogReadConvo',
                'models.ChatBskyConvoDefs.LogAddMember',
                'models.ChatBskyConvoDefs.LogRemoveMember',
                'models.ChatBskyConvoDefs.LogMemberJoin',
                'models.ChatBskyConvoDefs.LogMemberLeave',
                'models.ChatBskyConvoDefs.LogLockConvo',
                'models.ChatBskyConvoDefs.LogUnlockConvo',
                'models.ChatBskyConvoDefs.LogLockConvoPermanently',
                'models.ChatBskyConvoDefs.LogEditGroup',
                'models.ChatBskyConvoDefs.LogCreateJoinLink',
                'models.ChatBskyConvoDefs.LogEditJoinLink',
                'models.ChatBskyConvoDefs.LogEnableJoinLink',
                'models.ChatBskyConvoDefs.LogDisableJoinLink',
                'models.ChatBskyConvoDefs.LogIncomingJoinRequest',
                'models.ChatBskyConvoDefs.LogApproveJoinRequest',
                'models.ChatBskyConvoDefs.LogRejectJoinRequest',
                'models.ChatBskyConvoDefs.LogOutgoingJoinRequest',
                'models.ChatBskyConvoDefs.LogWithdrawIncomingJoinRequest',
                'models.ChatBskyConvoDefs.LogWithdrawOutgoingJoinRequest',
                'models.ChatBskyConvoDefs.LogReadJoinRequests',
            ]
        ]
    ]:
        """Get the items of this page."""
        return self.logs


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._get_log import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
