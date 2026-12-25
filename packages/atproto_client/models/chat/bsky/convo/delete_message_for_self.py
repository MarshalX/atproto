#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.convo.deleteMessageForSelf`."""

    convo_id: str  #: Convo id.
    message_id: str  #: Message id.


class DataDict(t.TypedDict):
    convo_id: str  #: Convo id.
    message_id: str  #: Message id.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._delete_message_for_self import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
