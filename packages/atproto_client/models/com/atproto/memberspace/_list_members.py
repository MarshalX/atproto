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
from atproto_client.models.com.atproto.memberspace.list_members import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.memberspace.listMembers`."""

    space: string_formats.SpaceRef  #: Space.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=100, ge=1, le=1000)  #: Limit.


ErrorName: te.TypeAlias = t.Literal['SpaceNotFound', 'NotAuthorized', 'PolicyMismatch', 'InvalidCursor']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.memberspace.listMembers',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('SpaceNotFound', 'NotAuthorized', 'PolicyMismatch', 'InvalidCursor'),
)
