#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.convo.acceptConvo`."""

    convo_id: str  #: Convo id.


class DataDict(t.TypedDict):
    convo_id: str  #: Convo id.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.acceptConvo`."""

    rev: t.Optional[str] = None  #: Rev when the convo was accepted. If not present, the convo was already accepted.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._accept_convo import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
