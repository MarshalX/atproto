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
from atproto_client.models.com.atproto.space.list_writers import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.space.listWriters`."""

    space: string_formats.SpaceRef  #: Space.
    cursor: t.Optional[str] = (
        None  #: Return repos updated after this space revision. Removed repos may be garbage collected after 72 hrs, so a syncer whose last seen space revision is older should list the whole writer set instead.
    )
    limit: int = Field(default=100, ge=1, le=1000)  #: Limit.


ErrorName: te.TypeAlias = t.Literal['SpaceNotFound', 'RepoTakendown', 'RepoDeactivated']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.space.listWriters',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('SpaceNotFound', 'RepoTakendown', 'RepoDeactivated'),
)
