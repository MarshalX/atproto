#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.graph.getSuggestedFollowsByActor`."""

    actor: string_formats.AtIdentifier  #: Actor.


class ParamsDict(t.TypedDict):
    actor: string_formats.AtIdentifier  #: Actor.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.graph.getSuggestedFollowsByActor`."""

    suggestions: t.List['models.AppBskyActorDefs.ProfileView']  #: Suggestions.
    is_fallback: t.Optional[bool] = (
        False  #: DEPRECATED, unused. Previously: if true, response has fallen-back to generic results, and is not scoped using relativeToDid.
    )
    rec_id: t.Optional[int] = None  #: DEPRECATED: use recIdStr instead.
    rec_id_str: t.Optional[str] = None  #: Snowflake for this recommendation, use when submitting recommendation events.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.graph._get_suggested_follows_by_actor import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
