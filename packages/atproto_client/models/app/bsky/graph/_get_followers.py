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
from atproto_client.models.app.bsky.graph.get_followers import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.graph.getFollowers`."""

    actor: string_formats.AtIdentifier  #: Actor.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    sort: t.Optional[t.Union[t.Literal['latest', 'top'], str]] = None  #: Sort.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.graph.getFollowers',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
