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
from atproto_client.models.tools.ozone.inbox.list_notifications import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.inbox.listNotifications`."""

    cursor: t.Optional[str] = None  #: Cursor.
    did: t.Optional[string_formats.Did] = (
        None  #: Account to preview. Only Ozone staff can read another account; this does not change its read state.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    reasons: t.Optional[
        t.List[
            t.Union[
                t.Literal[
                    'reportResolved',
                    'reportReopened',
                    'actionTaken',
                    'actionReversed',
                    'appealResolved',
                    'standingChanged',
                ],
                str,
            ]
        ]
    ] = None  #: Reasons.
    section: t.Optional[t.Union[t.Literal['reports', 'subjects', 'accountStatus'], str]] = None  #: Section.
    unread_only: bool = False  #: Unread only.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.inbox.listNotifications',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
