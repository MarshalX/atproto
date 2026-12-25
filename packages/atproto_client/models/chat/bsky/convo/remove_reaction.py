#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, strict_lexicon

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.convo.removeReaction`."""

    convo_id: str  #: Convo id.
    message_id: str  #: Message id.
    value: te.Annotated[
        str,
        Field(min_length=1, max_length=64),
        strict_lexicon.StringLength(max_bytes=64, min_graphemes=1, max_graphemes=1),
    ]  #: Value.


class DataDict(t.TypedDict):
    convo_id: str  #: Convo id.
    message_id: str  #: Message id.
    value: str  #: Value.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.removeReaction`."""

    message: 'models.ChatBskyConvoDefs.MessageView'  #: Message.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._remove_reaction import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
