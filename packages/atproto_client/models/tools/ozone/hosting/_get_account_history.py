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
from atproto_client.models.tools.ozone.hosting.get_account_history import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.hosting.getAccountHistory`."""

    did: string_formats.Did  #: Did.
    cursor: t.Optional[str] = None  #: Cursor.
    events: t.Optional[
        t.List[
            t.Union[
                t.Literal['accountCreated', 'emailUpdated', 'emailConfirmed', 'passwordUpdated', 'handleUpdated'], str
            ]
        ]
    ] = None  #: Events.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.hosting.getAccountHistory',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
