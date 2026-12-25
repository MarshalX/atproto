#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.moderation.updateActorAccess`."""

    actor: string_formats.Did  #: Actor.
    allow_access: bool  #: Allow access.
    ref: t.Optional[str] = None  #: Ref.


class DataDict(t.TypedDict):
    actor: string_formats.Did  #: Actor.
    allow_access: bool  #: Allow access.
    ref: te.NotRequired[t.Optional[str]]  #: Ref.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.moderation._update_actor_access import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
