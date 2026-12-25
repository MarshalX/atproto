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
from atproto_client.models.chat.bsky.convo.list_convos import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.convo.listConvos`."""

    cursor: t.Optional[str] = None  #: Cursor.
    kind: t.Optional[t.Union[t.Literal['direct', 'group'], str]] = None  #: Filter by conversation kind.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    lock_status: t.Optional[t.Union[t.Literal['unlocked', 'locked', 'locked-permanently'], str]] = (
        None  #: Filter by conversation lock status. Values follow chat.bsky.convo.defs#convoLockStatus.
    )
    read_state: t.Optional[t.Union[t.Literal['unread'], str]] = None  #: Read state.
    status: t.Optional[t.Union[t.Literal['request', 'accepted'], str]] = (
        None  #: Filter convos by their status. It is discouraged to call with "request" and preferred to call chat.bsky.convo.listConvoRequests, which also includes group join requests made by the user.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='chat.bsky.convo.listConvos',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
