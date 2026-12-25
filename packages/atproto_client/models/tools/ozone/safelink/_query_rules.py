#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, strict_lexicon, string_formats
from atproto_client.models.tools.ozone.safelink.query_rules import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.safelink.queryRules`."""

    actions: t.Optional[t.List[str]] = None  #: Filter by action types.
    created_by: t.Optional[string_formats.Did] = None  #: Filter by rule creator.
    cursor: t.Optional[str] = None  #: Cursor for pagination.
    limit: int = Field(default=50, ge=1, le=100)  #: Maximum number of results to return.
    pattern_type: t.Optional[str] = None  #: Filter by pattern type.
    reason: t.Optional[str] = None  #: Filter by reason type.
    sort_direction: t.Union[t.Literal['asc', 'desc'], str] = 'desc'  #: Sort direction.
    source: te.Annotated[t.Optional[str], Field(max_length=128), strict_lexicon.StringLength(max_bytes=128)] = (
        None  #: Filter by exact rule source. Omit to include all sources.
    )
    urls: t.Optional[t.List[str]] = None  #: Filter by specific URLs or domains.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='tools.ozone.safelink.queryRules',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
)
