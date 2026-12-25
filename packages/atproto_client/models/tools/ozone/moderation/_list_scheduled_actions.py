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
from atproto_client.models.tools.ozone.moderation.list_scheduled_actions import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.moderation.listScheduledActions`."""

    statuses: t.List[t.Union[t.Literal['pending', 'executed', 'cancelled', 'failed'], str]] = Field(
        min_length=1
    )  #: Filter actions by status.
    cursor: t.Optional[str] = None  #: Cursor for pagination.
    ends_before: t.Optional[string_formats.DateTime] = None  #: Filter actions scheduled to execute before this time.
    limit: int = Field(default=50, ge=1, le=100)  #: Maximum number of results to return.
    starts_after: t.Optional[string_formats.DateTime] = None  #: Filter actions scheduled to execute after this time.
    subjects: te.Annotated[t.Optional[t.List[string_formats.Did]], Field(max_length=100)] = (
        None  #: Filter actions for specific DID subjects.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='tools.ozone.moderation.listScheduledActions',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
)
