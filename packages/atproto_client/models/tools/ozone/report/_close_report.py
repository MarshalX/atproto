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
from atproto_client.models.tools.ozone.report.close_report import Response

if t.TYPE_CHECKING:
    from atproto_client.models.unknown_type import UnknownInputType


__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.report.closeReport`."""

    report_id: int = Field(ge=1)  #: Report id.
    action_event_id: te.Annotated[t.Optional[int], Field(ge=1)] = (
        None  #: An existing action on the reported subject or its owning account. The action may predate the report. The link records the outcome without applying the action again.
    )
    internal_note: t.Optional[str] = None  #: Optional moderator-only note recorded on the closure.
    is_automated: bool = False  #: Is automated.
    meta: t.Optional['UnknownInputType'] = (
        None  #: Optional metadata for the close activity. The server controls lifecycle and resolution fields.
    )
    override_active_review: bool = False  #: Allow closing an assigned or escalated report.


ErrorName: te.TypeAlias = t.Literal['ReportNotFound', 'InvalidActionEvent', 'InvalidStateTransition']


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='tools.ozone.report.closeReport',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=('ReportNotFound', 'InvalidActionEvent', 'InvalidStateTransition'),
)
