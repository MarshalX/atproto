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
from atproto_client.models.app.bsky.unspecced.get_atmosphere_recommendations import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getAtmosphereRecommendations`."""

    kind: t.Union[
        t.Literal['articles', 'publications', 'galleries'], str
    ]  #: Recommendation kind. Each kind has its own recommendation source and feedback destination. Unknown kinds are rejected.
    langs: t.Optional[t.List[string_formats.Language]] = (
        None  #: Preferred languages for recommendations. Overrides the Accept-Language header when nonempty.
    )
    limit: int = Field(default=25, ge=1, le=100)  #: Limit.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.getAtmosphereRecommendations',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
