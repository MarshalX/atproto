#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.video.getUploadLimits`."""

    can_upload: bool  #: Can upload.
    error: t.Optional[str] = None  #: Error.
    message: t.Optional[str] = None  #: Message.
    remaining_daily_bytes: t.Optional[int] = None  #: Remaining daily bytes.
    remaining_daily_videos: t.Optional[int] = None  #: Remaining daily videos.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.video._get_upload_limits import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
