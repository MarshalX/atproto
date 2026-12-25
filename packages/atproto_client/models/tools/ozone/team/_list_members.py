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
from atproto_client.models.tools.ozone.team.list_members import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.team.listMembers`."""

    cursor: t.Optional[str] = None  #: Cursor.
    disabled: t.Optional[bool] = None  #: Disabled.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    q: t.Optional[str] = None  #: Q.
    roles: t.Optional[t.List[str]] = None  #: Roles.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.team.listMembers',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
