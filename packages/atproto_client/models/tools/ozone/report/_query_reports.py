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
from atproto_client.models.tools.ozone.report.query_reports import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.report.queryReports`."""

    status: t.Union[t.Literal['open', 'closed', 'escalated', 'queued', 'assigned'], str]  #: Filter by report status.
    assigned_to: t.Optional[string_formats.Did] = (
        None  #: Filter by the DID of the moderator permanently assigned to the report.
    )
    collections: te.Annotated[t.Optional[t.List[string_formats.Nsid]], Field(max_length=20)] = (
        None  #: If specified, reports where the subject belongs to the given collections will be returned. When subjectType is set to 'account', this will be ignored.
    )
    cursor: t.Optional[str] = None  #: Cursor.
    did: t.Optional[string_formats.Did] = (
        None  #: Filter to reports where the subject is this DID or any record owned by this DID. Unlike `subject` (which scopes to a specific account or record), this returns all reports tied to the DID across both account-level and record-level subjects.
    )
    is_muted: bool = False  #: Filter by muted status. true returns only muted reports, false returns only unmuted reports. Defaults to false.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    queue_id: t.Optional[int] = None  #: Filter by queue ID. Use -1 for unassigned reports.
    report_types: t.Optional[t.List[str]] = (
        None  #: Filter by report types (fully qualified string in the format of com.atproto.moderation.defs#reason<name>).
    )
    reported_after: t.Optional[string_formats.DateTime] = None  #: Retrieve reports created after a given timestamp.
    reported_before: t.Optional[string_formats.DateTime] = None  #: Retrieve reports created before a given timestamp.
    sort_direction: t.Literal['asc', 'desc'] = 'desc'  #: Sort direction.
    sort_field: t.Literal['createdAt', 'updatedAt'] = 'createdAt'  #: Sort field.
    subject: t.Optional[string_formats.Uri] = None  #: Filter by subject DID or AT-URI.
    subject_type: t.Optional[t.Union[t.Literal['account', 'record', 'message', 'conversation'], str]] = (
        None  #: If specified, reports of the given subject type will be returned.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.report.queryReports',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
