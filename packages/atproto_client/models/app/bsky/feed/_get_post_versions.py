#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.app.bsky.feed.get_post_versions import Params, Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['NotFound']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.feed.getPostVersions',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('NotFound',),
)
