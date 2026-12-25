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
from atproto_client.models.com.atproto.admin.get_invite_codes import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.admin.getInviteCodes`."""

    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=100, ge=1, le=500)  #: Limit.
    sort: t.Union[t.Literal['recent', 'usage'], str] = 'recent'  #: Sort.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.admin.getInviteCodes',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
