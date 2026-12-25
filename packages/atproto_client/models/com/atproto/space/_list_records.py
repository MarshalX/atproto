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
from atproto_client.models.com.atproto.space.list_records import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.space.listRecords`."""

    repo: string_formats.Did  #: Repo.
    space: string_formats.SpaceRef  #: Space.
    collection: t.Optional[string_formats.Nsid] = None  #: If omitted, lists records across all collections.
    cursor: t.Optional[str] = None  #: Cursor.
    exclude_values: bool = False  #: Exclude values.
    limit: int = Field(default=50, ge=1, le=1000)  #: Limit.


ErrorName: te.TypeAlias = t.Literal[
    'SpaceNotFound', 'RepoNotFound', 'RepoTakendown', 'RepoSuspended', 'RepoDeactivated', 'InvalidCursor'
]


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.space.listRecords',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('SpaceNotFound', 'RepoNotFound', 'RepoTakendown', 'RepoSuspended', 'RepoDeactivated', 'InvalidCursor'),
)
