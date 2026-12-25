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
from atproto_client.models.com.atproto.space.list_spaces import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.space.listSpaces`."""

    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    space_did: t.Optional[string_formats.Did] = None  #: Filter to spaces with this DID as their authority.
    space_type: t.Optional[string_formats.Nsid] = None  #: Space type.


ErrorName: te.TypeAlias = t.Literal['InvalidCursor']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.space.listSpaces',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('InvalidCursor',),
)
