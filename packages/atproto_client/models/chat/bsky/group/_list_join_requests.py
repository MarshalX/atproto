#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base
from atproto_client.models.chat.bsky.group.list_join_requests import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.group.listJoinRequests`."""

    convo_id: str  #: Convo id.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.


ErrorName: te.TypeAlias = t.Literal['InvalidConvo', 'InsufficientRole']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='chat.bsky.group.listJoinRequests',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('InvalidConvo', 'InsufficientRole'),
)
