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
from atproto_client.models.com.atproto.sync.list_blobs import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.sync.listBlobs`."""

    did: string_formats.Did  #: The DID of the repo.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=500, ge=1, le=1000)  #: Limit.
    since: t.Optional[string_formats.Tid] = None  #: Optional revision of the repo to list blobs since.


ErrorName: te.TypeAlias = t.Literal['RepoNotFound', 'RepoTakendown', 'RepoSuspended', 'RepoDeactivated']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.sync.listBlobs',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('RepoNotFound', 'RepoTakendown', 'RepoSuspended', 'RepoDeactivated'),
)
