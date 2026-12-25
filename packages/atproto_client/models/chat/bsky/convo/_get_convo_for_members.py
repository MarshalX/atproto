#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.chat.bsky.convo.get_convo_for_members import Params, Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal[
    'AccountSuspended', 'BlockedActor', 'BlockedSubject', 'MessagesDisabled', 'NotFollowedBySender', 'RecipientNotFound'
]


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='chat.bsky.convo.getConvoForMembers',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=(
        'AccountSuspended',
        'BlockedActor',
        'BlockedSubject',
        'MessagesDisabled',
        'NotFollowedBySender',
        'RecipientNotFound',
    ),
)
