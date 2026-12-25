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
from atproto_client.models.app.bsky.actor.search_actors import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.actor.searchActors`."""

    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=25, ge=1, le=100)  #: Limit.
    q: t.Optional[str] = (
        None  #: Search query string. Syntax, phrase, boolean, and faceting is unspecified, but Lucene query syntax is recommended.
    )
    term: t.Optional[str] = None  #: DEPRECATED: use 'q' instead.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.actor.searchActors',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
