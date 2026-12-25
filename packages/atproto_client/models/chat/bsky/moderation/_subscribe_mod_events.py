#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.chat.bsky.moderation.subscribe_mod_events import (
    EventChatAccepted,
    EventConvoFirstMessage,
    EventGroupChatCreated,
    EventGroupChatJoinRequest,
    EventGroupChatJoinRequestApproved,
    EventGroupChatJoinRequestRejected,
    EventGroupChatMemberAdded,
    EventGroupChatMemberJoined,
    EventGroupChatMemberLeft,
    EventGroupChatUpdated,
    EventRateLimitExceeded,
    Params,
)

__all__ = ['ErrorName', 'Main', 'Message', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['FutureCursor', 'ConsumerTooSlow']


Message: te.TypeAlias = t.Union[
    EventConvoFirstMessage,
    EventGroupChatCreated,
    EventGroupChatMemberAdded,
    EventGroupChatMemberJoined,
    EventGroupChatJoinRequest,
    EventGroupChatJoinRequestApproved,
    EventGroupChatJoinRequestRejected,
    EventChatAccepted,
    EventGroupChatMemberLeft,
    EventGroupChatUpdated,
    EventRateLimitExceeded,
]


Main: te.Final['method.Subscription[ServerParams, Message]'] = method.Subscription(
    nsid='chat.bsky.moderation.subscribeModEvents',
    params=ServerParams,
    message_refs={
        '#eventConvoFirstMessage': EventConvoFirstMessage,
        '#eventGroupChatCreated': EventGroupChatCreated,
        '#eventGroupChatMemberAdded': EventGroupChatMemberAdded,
        '#eventGroupChatMemberJoined': EventGroupChatMemberJoined,
        '#eventGroupChatJoinRequest': EventGroupChatJoinRequest,
        '#eventGroupChatJoinRequestApproved': EventGroupChatJoinRequestApproved,
        '#eventGroupChatJoinRequestRejected': EventGroupChatJoinRequestRejected,
        '#eventChatAccepted': EventChatAccepted,
        '#eventGroupChatMemberLeft': EventGroupChatMemberLeft,
        '#eventGroupChatUpdated': EventGroupChatUpdated,
        '#eventRateLimitExceeded': EventRateLimitExceeded,
    },
    errors=('FutureCursor', 'ConsumerTooSlow'),
)
