#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.com.atproto.sync.subscribe_repos import Account, Commit, Identity, Info, Params, Sync

__all__ = ['ErrorName', 'Main', 'Message', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['FutureCursor', 'ConsumerTooSlow']


Message: te.TypeAlias = t.Union[Commit, Sync, Identity, Account, Info]


Main: te.Final['method.Subscription[ServerParams, Message]'] = method.Subscription(
    nsid='com.atproto.sync.subscribeRepos',
    params=ServerParams,
    message_refs={'#commit': Commit, '#sync': Sync, '#identity': Identity, '#account': Account, '#info': Info},
    errors=('FutureCursor', 'ConsumerTooSlow'),
)
