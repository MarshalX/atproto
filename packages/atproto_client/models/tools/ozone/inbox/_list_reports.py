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
from atproto_client.models.tools.ozone.inbox.list_reports import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.inbox.listReports`."""

    cursor: t.Optional[str] = None  #: An opaque cursor for pagination.
    did: t.Optional[string_formats.Did] = (
        None  #: Account to preview. Defaults to the authenticated account; another account requires an active moderator, triage, or admin credential.
    )
    filter: t.Literal['all', 'pending', 'resolved', 'unread'] = (
        'all'  #: Filter report activity. unread includes reports whose updatedAt is after the reports section's seenAt watermark.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    sort_direction: t.Literal['asc', 'desc'] = 'desc'  #: Sort direction.
    sort_field: t.Literal['createdAt', 'updatedAt'] = 'updatedAt'  #: Sort field.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.inbox.listReports',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
