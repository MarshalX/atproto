#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.actor.getProfiles`."""

    dids: t.List[string_formats.Did] = Field(max_length=200)  #: Dids.
    moderation_options: t.Optional['models.InternalBskyModerationDefs.ModerationOptions'] = None  #: Moderation options.
    social_proof: te.Annotated[t.Optional[t.List[string_formats.Did]], Field(max_length=200)] = (
        None  #: DIDs to hydrate social proof for. DIDs not also present in dids are ignored.
    )


class DataDict(t.TypedDict):
    dids: t.List[string_formats.Did]  #: Dids.
    moderation_options: te.NotRequired[
        t.Optional['models.InternalBskyModerationDefs.ModerationOptions']
    ]  #: Moderation options.
    social_proof: te.NotRequired[
        t.Optional[t.List[string_formats.Did]]
    ]  #: DIDs to hydrate social proof for. DIDs not also present in dids are ignored.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`internal.bsky.actor.getProfiles`."""

    profiles: t.List['models.AppBskyActorDefs.ProfileViewDetailed']  #: Profiles.


if t.TYPE_CHECKING:
    from atproto_client.models.internal.bsky.actor._get_profiles import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
