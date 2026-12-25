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
from atproto_client.models.tools.ozone.safelink.query_events import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.safelink.queryEvents`."""

    cursor: t.Optional[str] = None  #: Cursor for pagination.
    limit: int = Field(default=50, ge=1, le=100)  #: Maximum number of results to return.
    pattern_type: t.Optional[str] = None  #: Filter by pattern type.
    sort_direction: t.Union[t.Literal['asc', 'desc'], str] = 'desc'  #: Sort direction.
    urls: t.Optional[t.List[str]] = None  #: Filter by specific URLs or domains.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='tools.ozone.safelink.queryEvents',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
)
