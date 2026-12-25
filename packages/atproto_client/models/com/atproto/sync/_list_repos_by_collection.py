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
from atproto_client.models.com.atproto.sync.list_repos_by_collection import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.sync.listReposByCollection`."""

    collection: string_formats.Nsid  #: Collection.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(
        default=500, ge=1, le=2000
    )  #: Maximum size of response set. Recommend setting a large maximum (1000+) when enumerating large DID lists.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.sync.listReposByCollection',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
