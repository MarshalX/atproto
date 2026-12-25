#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.actor.getProfiles`."""

    actors: t.List[string_formats.AtIdentifier] = Field(max_length=25)  #: Actors.


class ParamsDict(t.TypedDict):
    actors: t.List[string_formats.AtIdentifier]  #: Actors.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.actor.getProfiles`."""

    profiles: t.List['models.AppBskyActorDefs.ProfileViewDetailed']  #: Profiles.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.actor._get_profiles import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
