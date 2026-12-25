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
    from atproto_client.models.unknown_type import UnknownType
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.notification.listNotifications`."""

    cursor: t.Optional[str] = None  #: Cursor.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.
    priority: t.Optional[bool] = None  #: Deprecated: this parameter is ignored.
    reasons: t.Optional[t.List[str]] = (
        None  #: Notification reasons to include in response. A reason that matches the reason property of #notification.
    )
    seen_at: t.Optional[string_formats.DateTime] = (
        None  #: Deprecated: this parameter is unsupported and will cause an error.
    )


class ParamsDict(t.TypedDict):
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.
    priority: te.NotRequired[t.Optional[bool]]  #: Deprecated: this parameter is ignored.
    reasons: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: Notification reasons to include in response. A reason that matches the reason property of #notification.
    seen_at: te.NotRequired[
        t.Optional[string_formats.DateTime]
    ]  #: Deprecated: this parameter is unsupported and will cause an error.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.notification.listNotifications`."""

    notifications: t.List['models.AppBskyNotificationListNotifications.Notification']  #: Notifications.
    cursor: t.Optional[str] = None  #: Cursor.
    priority: t.Optional[bool] = None  #: Deprecated: this field is no longer populated.
    seen_at: t.Optional[string_formats.DateTime] = None  #: Seen at.

    def get_page_items(self) -> t.List['models.AppBskyNotificationListNotifications.Notification']:
        """Get the items of this page."""
        return self.notifications


class Notification(base.ModelBase):
    """Definition model for :obj:`app.bsky.notification.listNotifications`."""

    author: 'models.AppBskyActorDefs.ProfileView'  #: Author.
    cid: string_formats.Cid  #: Cid.
    indexed_at: string_formats.DateTime  #: Indexed at.
    is_read: bool  #: Is read.
    reason: t.Union[
        t.Literal[
            'like',
            'repost',
            'follow',
            'mention',
            'reply',
            'quote',
            'starterpack-joined',
            'verified',
            'unverified',
            'like-via-repost',
            'repost-via-repost',
            'subscribed-post',
            'contact-match',
        ],
        str,
    ]  #: The reason why this notification was delivered - e.g. your post was liked, or you received a new follower.
    record: 'UnknownType'  #: Record.
    uri: string_formats.AtUri  #: Uri.
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    reason_subject: t.Optional[string_formats.AtUri] = None  #: Reason subject.
    starter_pack: t.Optional['models.AppBskyGraphDefs.StarterPackViewBasic'] = (
        None  #: The starter pack associated with this notification. Present when the notification is for a follow originating from a starter pack.
    )

    py_type: t.Literal['app.bsky.notification.listNotifications#notification'] = Field(
        default='app.bsky.notification.listNotifications#notification', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.notification._list_notifications import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
