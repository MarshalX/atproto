#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.group.createGroup`."""

    members: t.List[string_formats.Did] = Field(
        max_length=10000
    )  #: The members to add to the group. The owner is automatically added. Implementations may enforce a lower maximum than the 10,000-item schema limit; Bluesky currently supports up to 100 total members. If the owner is included in this list, the list may contain up to the implementation's total member limit. Otherwise, it may contain one fewer.
    name: te.Annotated[
        str, Field(min_length=1, max_length=500), strict_lexicon.StringLength(max_bytes=500, max_graphemes=50)
    ]  #: Name.


class DataDict(t.TypedDict):
    members: t.List[
        string_formats.Did
    ]  #: The members to add to the group. The owner is automatically added. Implementations may enforce a lower maximum than the 10,000-item schema limit; Bluesky currently supports up to 100 total members. If the owner is included in this list, the list may contain up to the implementation's total member limit. Otherwise, it may contain one fewer.
    name: str  #: Name.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.group.createGroup`."""

    convo: 'models.ChatBskyConvoDefs.ConvoView'  #: Convo.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.group._create_group import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
