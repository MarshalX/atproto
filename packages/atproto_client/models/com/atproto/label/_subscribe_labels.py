#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.com.atproto.label.subscribe_labels import Info, Labels, Params

__all__ = ['ErrorName', 'Main', 'Message', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['FutureCursor']


Message: te.TypeAlias = t.Union[Labels, Info]


Main: te.Final['method.Subscription[ServerParams, Message]'] = method.Subscription(
    nsid='com.atproto.label.subscribeLabels',
    params=ServerParams,
    message_refs={'#labels': Labels, '#info': Info},
    errors=('FutureCursor',),
)
