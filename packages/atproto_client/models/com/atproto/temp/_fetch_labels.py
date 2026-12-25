#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base
from atproto_client.models.com.atproto.temp.fetch_labels import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.temp.fetchLabels`."""

    limit: int = Field(default=50, ge=1, le=250)  #: Limit.
    since: t.Optional[int] = None  #: Since.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.temp.fetchLabels',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
