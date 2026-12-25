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
from atproto_client.models.tools.ozone.set.query_sets import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.set.querySets`."""

    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    name_prefix: t.Optional[str] = None  #: Name prefix.
    sort_by: t.Literal['name', 'createdAt', 'updatedAt'] = 'name'  #: Sort by.
    sort_direction: t.Literal['asc', 'desc'] = 'asc'  #: Defaults to ascending order of name field.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.set.querySets',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
