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
from atproto_client.models.com.atproto.space.list_repo_ops import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.space.listRepoOps`."""

    repo: string_formats.Did  #: Repo.
    space: string_formats.SpaceRef  #: Space.
    cursor: t.Optional[str] = None  #: Cursor.
    exclude_values: bool = False  #: Exclude values.
    limit: int = Field(default=100, ge=1, le=1000)  #: Limit.
    since: t.Optional[string_formats.Tid] = None  #: Since.


ErrorName: te.TypeAlias = t.Literal[
    'InvalidSpaceMac',
    'SpaceNotFound',
    'RepoNotFound',
    'RepoTakendown',
    'RepoSuspended',
    'RepoDeactivated',
    'InvalidCursor',
]


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.space.listRepoOps',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=(
        'InvalidSpaceMac',
        'SpaceNotFound',
        'RepoNotFound',
        'RepoTakendown',
        'RepoSuspended',
        'RepoDeactivated',
        'InvalidCursor',
    ),
)
