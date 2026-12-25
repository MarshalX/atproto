#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.moderation.getEvent`."""

    id: int  #: Id.


class ParamsDict(t.TypedDict):
    id: int  #: Id.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.moderation._get_event import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
