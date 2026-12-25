#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models import base, string_formats
from atproto_client.models.app.bsky.labeler.get_services import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.labeler.getServices`."""

    dids: t.List[string_formats.Did]  #: Dids.
    detailed: bool = False  #: Detailed.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.labeler.getServices',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
