#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.queue.assignModerator`."""

    did: str  #: DID to be assigned.
    queue_id: int  #: The ID of the queue to assign the user to.


class DataDict(t.TypedDict):
    did: str  #: DID to be assigned.
    queue_id: int  #: The ID of the queue to assign the user to.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.queue._assign_moderator import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
