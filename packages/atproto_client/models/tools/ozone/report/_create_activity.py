#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models  # noqa: TC001
from atproto_client.models import base, unknown_union
from atproto_client.models.tools.ozone.report.create_activity import Response

if t.TYPE_CHECKING:
    from atproto_client.models.unknown_type import UnknownInputType


__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.report.createActivity`."""

    activity: unknown_union.OpenUnion[
        t.Union[
            'models.ToolsOzoneReportDefs.QueueActivity',
            'models.ToolsOzoneReportDefs.AssignmentActivity',
            'models.ToolsOzoneReportDefs.EscalationActivity',
            'models.ToolsOzoneReportDefs.CloseActivity',
            'models.ToolsOzoneReportDefs.ReopenActivity',
            'models.ToolsOzoneReportDefs.NoteActivity',
        ]
    ]  #: The type of activity to record.
    event_id: t.Optional[int] = (
        None  #: ID of the report moderation event. Resolves to the report created from that event. Exactly one of reportId or eventId must be provided.
    )
    internal_note: t.Optional[str] = None  #: Optional moderator-only note. Not visible to reporters.
    is_automated: bool = False  #: Set true when this activity is triggered by an automated process. Defaults to false.
    meta: t.Optional['UnknownInputType'] = (
        None  #: Optional metadata for the report activities. Lifecycle and resolution fields are controlled by the service.
    )
    public_note: t.Optional[str] = None  #: Optional public-facing note, potentially visible to the reporter.
    report_id: t.Optional[int] = (
        None  #: ID of the report to record activity on. Exactly one of reportId or eventId must be provided.
    )


ErrorName: te.TypeAlias = t.Literal['ReportNotFound', 'InvalidStateTransition', 'AlreadyInTargetState']


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='tools.ozone.report.createActivity',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=('ReportNotFound', 'InvalidStateTransition', 'AlreadyInTargetState'),
)
