#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader, string_formats


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.actor.getProfile`."""

    actor: string_formats.AtIdentifier  #: Handle or DID of account to fetch profile of.


class ParamsDict(t.TypedDict):
    actor: string_formats.AtIdentifier  #: Handle or DID of account to fetch profile of.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.actor._get_profile import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
