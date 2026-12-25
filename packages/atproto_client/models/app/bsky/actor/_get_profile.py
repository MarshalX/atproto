#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models
from atproto_client.models.app.bsky.actor.get_profile import Params

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, models.AppBskyActorDefs.ProfileViewDetailed]'] = method.Query(
    nsid='app.bsky.actor.getProfile',
    params=ServerParams,
    output_ref=method.Lazy(lambda: models.AppBskyActorDefs.ProfileViewDetailed),
    output_encoding='application/json',
)
