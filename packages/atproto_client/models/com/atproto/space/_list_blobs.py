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
from atproto_client.models.com.atproto.space.list_blobs import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.space.listBlobs`."""

    repo: string_formats.Did  #: Repo.
    space: string_formats.SpaceRef  #: Space.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=500, ge=1, le=1000)  #: Limit.


ErrorName: te.TypeAlias = t.Literal[
    'SpaceNotFound', 'RepoNotFound', 'RepoTakendown', 'RepoSuspended', 'RepoDeactivated'
]


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.space.listBlobs',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('SpaceNotFound', 'RepoNotFound', 'RepoTakendown', 'RepoSuspended', 'RepoDeactivated'),
)
