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
from atproto_client.models.app.bsky.unspecced.search_starter_packs_skeleton import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.searchStarterPacksSkeleton`."""

    q: str  #: Search query string; syntax, phrase, boolean, and faceting is unspecified, but Lucene query syntax is recommended.
    cursor: t.Optional[str] = (
        None  #: Optional pagination mechanism; may not necessarily allow scrolling through entire result set.
    )
    limit: int = Field(default=25, ge=1, le=100)  #: Limit.
    viewer: t.Optional[string_formats.Did] = (
        None  #: DID of the account making the request (not included for public/unauthenticated queries).
    )


ErrorName: te.TypeAlias = t.Literal['BadQueryString']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.searchStarterPacksSkeleton',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('BadQueryString',),
)
