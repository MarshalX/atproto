#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models import base
from atproto_client.models.chat.bsky.convo.get_unread_counts import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.convo.getUnreadCounts`."""

    include_group_chats: bool = True  #: When false, group convos are excluded from the counts.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='chat.bsky.convo.getUnreadCounts',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
