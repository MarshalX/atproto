#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models  # noqa: TC001
from atproto_client.models import base
from atproto_client.models.chat.bsky.group.create_join_link import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`chat.bsky.group.createJoinLink`."""

    convo_id: str  #: Convo id.
    join_rule: 'models.ChatBskyGroupDefs.JoinRule'  #: Join rule.
    require_approval: bool = False  #: Require approval.


ErrorName: te.TypeAlias = t.Literal['EnabledJoinLinkAlreadyExists', 'InvalidConvo', 'InsufficientRole']


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='chat.bsky.group.createJoinLink',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=('EnabledJoinLinkAlreadyExists', 'InvalidConvo', 'InsufficientRole'),
)
