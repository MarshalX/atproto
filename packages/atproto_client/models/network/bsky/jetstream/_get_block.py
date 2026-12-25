#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.network.bsky.jetstream.get_block import Params, Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['SegmentNotFound', 'BlockNotFound']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='network.bsky.jetstream.getBlock',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/octet-stream',
    errors=('SegmentNotFound', 'BlockNotFound'),
)
