#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client.models.unknown_type import UnknownInputType
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.report.closeReports`."""

    subject: (
        string_formats.Uri
    )  #: Subject DID (account-level reports) or AT-URI (record-level reports) whose reports should be closed.
    action_event_id: te.Annotated[t.Optional[int], Field(ge=1)] = (
        None  #: Optional existing moderation event that closes reports. It must target the exact subject or its owning account; account-wide closure requires an account event. The event is linked to each closed report and may predate the report. The link does not imply the action is still in effect.
    )
    excluded_report_types: t.Optional[t.List[str]] = (
        None  #: Reports of these types (fully qualified reason NSIDs) are excluded from closure and left unchanged. When omitted or empty, no report types are excluded.
    )
    include_all_owned: t.Optional[bool] = (
        False  #: If true, also close reports on all subjects owned by the account, including records, messages, and conversations. Only valid when subject is an account DID.
    )
    internal_note: t.Optional[str] = (
        None  #: Optional moderator-only note recorded on each close activity. Not visible to reporters.
    )
    is_automated: t.Optional[bool] = (
        False  #: Set true when this action is triggered by an automated process. Defaults to false.
    )
    meta: t.Optional['UnknownInputType'] = (
        None  #: Optional metadata for the report activities. Lifecycle and resolution fields are controlled by the service.
    )
    report_id: te.Annotated[t.Optional[int], Field(ge=1)] = (
        None  #: An explicitly targeted report in the requested subject scope. It is included even if assigned, escalated, or not in reportTypes; excludedReportTypes still applies.
    )
    report_types: t.Optional[t.List[str]] = (
        None  #: If nonempty, eligible reports of the given report types (fully qualified reason NSIDs) are closed, in addition to reportId. When omitted or empty, all eligible reports in the requested subject scope are targeted, except excludedReportTypes. Assigned, escalated, and actively assigned reports are excluded unless explicitly targeted by reportId.
    )


class DataDict(t.TypedDict):
    subject: (
        string_formats.Uri
    )  #: Subject DID (account-level reports) or AT-URI (record-level reports) whose reports should be closed.
    action_event_id: te.NotRequired[
        t.Optional[int]
    ]  #: Optional existing moderation event that closes reports. It must target the exact subject or its owning account; account-wide closure requires an account event. The event is linked to each closed report and may predate the report. The link does not imply the action is still in effect.
    excluded_report_types: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: Reports of these types (fully qualified reason NSIDs) are excluded from closure and left unchanged. When omitted or empty, no report types are excluded.
    include_all_owned: te.NotRequired[
        t.Optional[bool]
    ]  #: If true, also close reports on all subjects owned by the account, including records, messages, and conversations. Only valid when subject is an account DID.
    internal_note: te.NotRequired[
        t.Optional[str]
    ]  #: Optional moderator-only note recorded on each close activity. Not visible to reporters.
    is_automated: te.NotRequired[
        t.Optional[bool]
    ]  #: Set true when this action is triggered by an automated process. Defaults to false.
    meta: te.NotRequired[
        t.Optional['UnknownInputType']
    ]  #: Optional metadata for the report activities. Lifecycle and resolution fields are controlled by the service.
    report_id: te.NotRequired[
        t.Optional[int]
    ]  #: An explicitly targeted report in the requested subject scope. It is included even if assigned, escalated, or not in reportTypes; excludedReportTypes still applies.
    report_types: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: If nonempty, eligible reports of the given report types (fully qualified reason NSIDs) are closed, in addition to reportId. When omitted or empty, all eligible reports in the requested subject scope are targeted, except excludedReportTypes. Assigned, escalated, and actively assigned reports are excluded unless explicitly targeted by reportId.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.report.closeReports`."""

    closed_count: int  #: Number of reports that were transitioned to closed.
    report_ids: t.List[int]  #: IDs of the reports that were closed.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.report._close_reports import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
