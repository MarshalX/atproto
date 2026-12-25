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
from atproto_client.models.tools.ozone.report.get_historical_stats import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.report.getHistoricalStats`."""

    cursor: t.Optional[str] = None  #: Pagination cursor.
    end_date: t.Optional[string_formats.DateTime] = None  #: Latest date to include (inclusive).
    limit: int = Field(default=30, ge=1, le=100)  #: Maximum number of entries to return.
    moderator_did: t.Optional[string_formats.Did] = None  #: Filter stats by moderator DID.
    queue_id: t.Optional[int] = None  #: Filter stats by queue. Use -1 for unqueued reports.
    report_types: t.Optional[t.List[str]] = None  #: Filter stats by report types.
    start_date: t.Optional[string_formats.DateTime] = None  #: Earliest date to include (inclusive).


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.report.getHistoricalStats',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
