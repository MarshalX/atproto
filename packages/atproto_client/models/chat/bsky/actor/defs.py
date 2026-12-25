#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union

MemberRole = t.Union[t.Literal['owner', 'standard'], str]  #: Member role


class ProfileViewBasic(base.ModelBase):
    """Definition model for :obj:`chat.bsky.actor.defs`."""

    did: string_formats.Did  #: Did.
    handle: string_formats.Handle  #: Handle.
    associated: t.Optional['models.AppBskyActorDefs.ProfileAssociated'] = None  #: Associated.
    avatar: t.Optional[string_formats.Uri] = None  #: Avatar.
    chat_disabled: t.Optional[bool] = None  #: Set to true when the actor cannot actively participate in conversations.
    created_at: t.Optional[string_formats.DateTime] = None  #: Created at.
    display_name: te.Annotated[
        t.Optional[str], Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)
    ] = None  #: Display name.
    kind: t.Optional[
        unknown_union.OpenUnion[
            t.Union[
                'models.ChatBskyActorDefs.DirectConvoMember',
                'models.ChatBskyActorDefs.GroupConvoMember',
                'models.ChatBskyActorDefs.PastGroupConvoMember',
            ]
        ]
    ] = None  #: Union field that has data specific to different kinds of convos.
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    verification: t.Optional['models.AppBskyActorDefs.VerificationState'] = None  #: Verification.
    viewer: t.Optional['models.AppBskyActorDefs.ViewerState'] = None  #: Viewer.

    py_type: t.Literal['chat.bsky.actor.defs#profileViewBasic'] = Field(
        default='chat.bsky.actor.defs#profileViewBasic', alias='$type', frozen=True
    )


class DirectConvoMember(base.ModelBase):
    """Definition model for :obj:`chat.bsky.actor.defs`."""

    py_type: t.Literal['chat.bsky.actor.defs#directConvoMember'] = Field(
        default='chat.bsky.actor.defs#directConvoMember', alias='$type', frozen=True
    )


class GroupConvoMember(base.ModelBase):
    """Definition model for :obj:`chat.bsky.actor.defs`. A current group convo member."""

    role: 'models.ChatBskyActorDefs.MemberRole'  #: The member's role within this conversation. Only present in group conversation member lists.
    added_by: t.Optional['models.ChatBskyActorDefs.ProfileViewBasic'] = (
        None  #: Who added this member. Only present if the member was added (instead of joining via link).
    )

    py_type: t.Literal['chat.bsky.actor.defs#groupConvoMember'] = Field(
        default='chat.bsky.actor.defs#groupConvoMember', alias='$type', frozen=True
    )


class PastGroupConvoMember(base.ModelBase):
    """Definition model for :obj:`chat.bsky.actor.defs`. A past group convo member."""

    py_type: t.Literal['chat.bsky.actor.defs#pastGroupConvoMember'] = Field(
        default='chat.bsky.actor.defs#pastGroupConvoMember', alias='$type', frozen=True
    )
