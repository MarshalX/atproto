#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.getAtmosphereRecommendedActivity`."""

    kind: t.Optional[t.Literal['article', 'gallery', 'publication']] = (
        None  #: Select only this kind before applying the limit. Omit for mixed article, gallery, and publication recommendations.
    )
    langs: t.Optional[t.List[string_formats.Language]] = (
        None  #: Preferred languages for recommendations. Overrides the Accept-Language header when nonempty.
    )
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.


class ParamsDict(t.TypedDict):
    kind: te.NotRequired[
        t.Optional[t.Literal['article', 'gallery', 'publication']]
    ]  #: Select only this kind before applying the limit. Omit for mixed article, gallery, and publication recommendations.
    langs: te.NotRequired[
        t.Optional[t.List[string_formats.Language]]
    ]  #: Preferred languages for recommendations. Overrides the Accept-Language header when nonempty.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.unspecced.getAtmosphereRecommendedActivity`."""

    items: t.List['models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.Item'] = Field(max_length=100)  #: Items.
    rec_id_str: str  #: Snowflake for this recommendation, use when submitting recommendation events.


class Item(base.ModelBase):
    """Definition model for :obj:`app.bsky.unspecced.getAtmosphereRecommendedActivity`."""

    view: unknown_union.OpenUnion[
        t.Union[
            'models.AppBskyEmbedExternal.ViewArticle',
            'models.AppBskyEmbedExternal.ViewGallery',
            'models.AppBskyEmbedExternal.ViewArticlePublication',
        ]
    ]  #: View.
    feed_context: te.Annotated[t.Optional[str], Field(max_length=2000)] = None  #: Feed context.

    py_type: t.Literal['app.bsky.unspecced.getAtmosphereRecommendedActivity#item'] = Field(
        default='app.bsky.unspecced.getAtmosphereRecommendedActivity#item', alias='$type', frozen=True
    )
