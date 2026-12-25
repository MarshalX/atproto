#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.app.bsky.unspecced.get_atmosphere_timeline_v2 import Params, Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.getAtmosphereTimelineV2',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
