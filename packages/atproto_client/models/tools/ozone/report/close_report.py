#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client.models.unknown_type import UnknownInputType
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.report.closeReport`."""

    report_id: int = Field(ge=1)  #: Report id.
    action_event_id: te.Annotated[t.Optional[int], Field(ge=1)] = (
        None  #: An existing action on the reported subject or its owning account. The action may predate the report. The link records the outcome without applying the action again.
    )
    internal_note: t.Optional[str] = None  #: Optional moderator-only note recorded on the closure.
    is_automated: t.Optional[bool] = False  #: Is automated.
    meta: t.Optional['UnknownInputType'] = (
        None  #: Optional metadata for the close activity. The server controls lifecycle and resolution fields.
    )
    override_active_review: t.Optional[bool] = False  #: Allow closing an assigned or escalated report.


class DataDict(t.TypedDict):
    report_id: int  #: Report id.
    action_event_id: te.NotRequired[
        t.Optional[int]
    ]  #: An existing action on the reported subject or its owning account. The action may predate the report. The link records the outcome without applying the action again.
    internal_note: te.NotRequired[t.Optional[str]]  #: Optional moderator-only note recorded on the closure.
    is_automated: te.NotRequired[t.Optional[bool]]  #: Is automated.
    meta: te.NotRequired[
        t.Optional['UnknownInputType']
    ]  #: Optional metadata for the close activity. The server controls lifecycle and resolution fields.
    override_active_review: te.NotRequired[t.Optional[bool]]  #: Allow closing an assigned or escalated report.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.report.closeReport`."""

    closed: bool  #: True when the report transitioned to closed. False when the report is already closed or the active review guard applies.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.report._close_report import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
