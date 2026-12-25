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
from atproto_client.models.tools.ozone.report.query_moderator_activity import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.report.queryModeratorActivity`."""

    created_after: string_formats.DateTime  #: Inclusive UTC lower bound.
    created_before: string_formats.DateTime  #: Exclusive UTC upper bound.
    moderator: string_formats.Did  #: Moderator.
    cursor: te.Annotated[t.Optional[str], Field(max_length=512), strict_lexicon.StringLength(max_bytes=512)] = (
        None  #: Cursor.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    types: te.Annotated[t.Optional[t.List[str]], Field(max_length=40)] = None  #: Types.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.report.queryModeratorActivity',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
