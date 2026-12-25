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
from atproto_client.models.app.bsky.unspecced.get_suggestions_skeleton import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getSuggestionsSkeleton`."""

    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    relative_to_did: t.Optional[string_formats.Did] = (
        None  #: DID of the account to get suggestions relative to. If not provided, suggestions will be based on the viewer.
    )
    viewer: t.Optional[string_formats.Did] = (
        None  #: DID of the account making the request (not included for public/unauthenticated queries). Used to boost followed accounts in ranking.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.getSuggestionsSkeleton',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
