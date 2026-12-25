#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.temp.checkSignupQueue`."""

    activated: bool  #: Activated.
    estimated_time_ms: t.Optional[int] = None  #: Estimated time ms.
    place_in_queue: t.Optional[int] = None  #: Place in queue.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.temp._check_signup_queue import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
