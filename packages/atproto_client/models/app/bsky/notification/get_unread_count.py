#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader, string_formats


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.notification.getUnreadCount`."""

    priority: t.Optional[bool] = None  #: Deprecated: this parameter is ignored.
    seen_at: t.Optional[string_formats.DateTime] = None  #: Seen at.


class ParamsDict(t.TypedDict):
    priority: te.NotRequired[t.Optional[bool]]  #: Deprecated: this parameter is ignored.
    seen_at: te.NotRequired[t.Optional[string_formats.DateTime]]  #: Seen at.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.notification.getUnreadCount`."""

    count: int  #: Count.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.notification._get_unread_count import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
