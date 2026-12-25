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
from atproto_client.models.app.bsky.unspecced.get_suggested_users_for_see_more import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getSuggestedUsersForSeeMore`."""

    category: t.Optional[str] = None  #: Category of users to get suggestions for.
    limit: int = Field(default=25, ge=1, le=50)  #: Limit.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.getSuggestedUsersForSeeMore',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
