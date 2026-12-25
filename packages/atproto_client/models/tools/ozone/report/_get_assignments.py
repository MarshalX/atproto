#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, string_formats
from atproto_client.models.tools.ozone.report.get_assignments import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.report.getAssignments`."""

    cursor: t.Optional[str] = None  #: Cursor.
    dids: te.Annotated[t.Optional[t.List[string_formats.Did]], Field(max_length=50)] = (
        None  #: If specified, returns assignments for these moderators only.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    only_active: bool = True  #: When true, only returns active assignments.
    report_ids: te.Annotated[t.Optional[t.List[int]], Field(max_length=50)] = (
        None  #: If specified, returns assignments for these reports only.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.report.getAssignments',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
