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
from atproto_client.models.tools.ozone.report.query_activities import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.report.queryActivities`."""

    activity_types: t.Optional[t.List[str]] = (
        None  #: Filter to specific activity types (e.g. closeActivity, escalationActivity). If omitted, all types are returned.
    )
    created_after: t.Optional[string_formats.DateTime] = (
        None  #: Retrieve activities created at or after a given timestamp.
    )
    created_before: t.Optional[string_formats.DateTime] = (
        None  #: Retrieve activities created at or before a given timestamp.
    )
    cursor: t.Optional[str] = None  #: Cursor of the form `<createdAtMs>::<activityId>`.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    sort_direction: t.Literal['asc', 'desc'] = 'desc'  #: Sort direction.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.report.queryActivities',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
