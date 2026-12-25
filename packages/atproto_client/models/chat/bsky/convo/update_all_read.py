#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.convo.updateAllRead`."""

    status: t.Optional[t.Union[t.Literal['request', 'accepted'], str]] = None  #: Status.


class DataDict(t.TypedDict):
    status: te.NotRequired[t.Optional[t.Union[t.Literal['request', 'accepted'], str]]]  #: Status.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.updateAllRead`."""

    updated_count: int  #: The count of updated convos.


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._update_all_read import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
