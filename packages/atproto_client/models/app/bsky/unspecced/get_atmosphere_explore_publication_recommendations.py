#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations`."""

    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.
    viewer: t.Optional[string_formats.Did] = (
        None  #: DID of the account making the request. Omitted for unauthenticated requests.
    )


class ParamsDict(t.TypedDict):
    limit: te.NotRequired[t.Optional[int]]  #: Limit.
    viewer: te.NotRequired[
        t.Optional[string_formats.Did]
    ]  #: DID of the account making the request. Omitted for unauthenticated requests.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations`."""

    publications: t.List['models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.Publication'] = Field(
        max_length=100
    )  #: Publications.
    rec_id_str: str  #: Snowflake for this recommendation, use when submitting recommendation events.


class Publication(base.ModelBase):
    """Definition model for :obj:`app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations`."""

    uri: string_formats.AtUri  #: Uri.
    feed_context: te.Annotated[t.Optional[str], Field(max_length=2000), strict_lexicon.StringLength(max_bytes=2000)] = (
        None  #: Feed context.
    )

    py_type: t.Literal['app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations#publication'] = Field(
        default='app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations#publication',
        alias='$type',
        frozen=True,
    )


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.unspecced._get_atmosphere_explore_publication_recommendations import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
