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
from atproto_client.models import base, unknown_union


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getAtmosphereRecommendations`."""

    kind: t.Union[
        t.Literal['articles', 'publications', 'galleries'], str
    ]  #: Recommendation kind. Each kind has its own recommendation source and feedback destination. Unknown kinds are rejected.
    langs: t.Optional[t.List[string_formats.Language]] = (
        None  #: Preferred languages for recommendations. Overrides the Accept-Language header when nonempty.
    )
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.


class ParamsDict(t.TypedDict):
    kind: t.Union[
        t.Literal['articles', 'publications', 'galleries'], str
    ]  #: Recommendation kind. Each kind has its own recommendation source and feedback destination. Unknown kinds are rejected.
    langs: te.NotRequired[
        t.Optional[t.List[string_formats.Language]]
    ]  #: Preferred languages for recommendations. Overrides the Accept-Language header when nonempty.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.unspecced.getAtmosphereRecommendations`."""

    feed_did: (
        string_formats.Did
    )  #: Service DID of the feed generator that receives interaction feedback for this recommendation batch.
    feed_uri: string_formats.AtUri  #: Feed URI to send interaction feedback for this recommendation batch to.
    items: t.List['models.AppBskyUnspeccedGetAtmosphereRecommendations.Item'] = Field(max_length=100)  #: Items.
    rec_id_str: str  #: Snowflake for this recommendation, use when submitting recommendation events.


class Item(base.ModelBase):
    """Definition model for :obj:`app.bsky.unspecced.getAtmosphereRecommendations`."""

    view: unknown_union.OpenUnion[
        t.Union[
            'models.AppBskyEmbedExternal.ViewArticle',
            'models.AppBskyEmbedExternal.ViewArticlePublication',
            'models.AppBskyEmbedExternal.ViewGallery',
        ]
    ]  #: View.
    feed_context: te.Annotated[t.Optional[str], Field(max_length=2000), strict_lexicon.StringLength(max_bytes=2000)] = (
        None  #: Feed context.
    )

    py_type: t.Literal['app.bsky.unspecced.getAtmosphereRecommendations#item'] = Field(
        default='app.bsky.unspecced.getAtmosphereRecommendations#item', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.unspecced._get_atmosphere_recommendations import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
