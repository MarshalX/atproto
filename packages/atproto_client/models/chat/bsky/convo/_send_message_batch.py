#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.chat.bsky.convo.send_message_batch import Data, Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal['ConvoLocked', 'InvalidConvo', 'ReplyTargetNotFound']


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='chat.bsky.convo.sendMessageBatch',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=('ConvoLocked', 'InvalidConvo', 'ReplyTargetNotFound'),
)
