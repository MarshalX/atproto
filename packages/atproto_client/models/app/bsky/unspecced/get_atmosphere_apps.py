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
    """Parameters model for :obj:`app.bsky.unspecced.getAtmosphereApps`."""

    category: te.Annotated[
        t.Optional[t.Union[t.Literal['featured'], str]],
        Field(max_length=100),
        strict_lexicon.StringLength(max_bytes=100),
    ] = None  #: Use 'featured' to return up to 10 featured apps in curated order. Other values match the app card's category exactly. Omit to return all apps.


class ParamsDict(t.TypedDict):
    category: te.NotRequired[
        t.Optional[t.Union[t.Literal['featured'], str]]
    ]  #: Use 'featured' to return up to 10 featured apps in curated order. Other values match the app card's category exactly. Omit to return all apps.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.unspecced.getAtmosphereApps`."""

    apps: t.List['models.AppBskyUnspeccedGetAtmosphereApps.AppCard'] = Field(max_length=100)  #: Apps.


class AppCard(base.ModelBase):
    """Definition model for :obj:`app.bsky.unspecced.getAtmosphereApps`."""

    banner: te.Annotated[
        t.Optional[string_formats.Uri], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)
    ] = None  #: The app's banner, using its account banner when available.
    category: te.Annotated[t.Optional[str], Field(max_length=100), strict_lexicon.StringLength(max_bytes=100)] = (
        None  #: Category.
    )
    description: te.Annotated[t.Optional[str], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)] = (
        None  #: Description.
    )
    id: te.Annotated[t.Optional[str], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)] = (
        None  #: Id.
    )
    logo: te.Annotated[
        t.Optional[string_formats.Uri], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)
    ] = None  #: The app's logo, using its account avatar when available.
    overlay_color: te.Annotated[
        t.Optional[str], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)
    ] = None  #: Hex color (#rrggbb) to show behind the app's avatar.
    profile: t.Optional['models.AppBskyActorDefs.ProfileViewDetailed'] = (
        None  #: The app's optional Bluesky account profile. Omitted when no profile is configured or the profile is unavailable.
    )
    title: te.Annotated[t.Optional[str], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)] = (
        None  #: Title.
    )
    url: te.Annotated[
        t.Optional[string_formats.Uri], Field(max_length=4096), strict_lexicon.StringLength(max_bytes=4096)
    ] = None  #: Url.

    py_type: t.Literal['app.bsky.unspecced.getAtmosphereApps#appCard'] = Field(
        default='app.bsky.unspecced.getAtmosphereApps#appCard', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.unspecced._get_atmosphere_apps import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
