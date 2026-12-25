#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader, string_formats


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.identity.resolveIdentity`."""

    identifier: string_formats.AtIdentifier  #: Handle or DID to resolve.


class ParamsDict(t.TypedDict):
    identifier: string_formats.AtIdentifier  #: Handle or DID to resolve.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.identity._resolve_identity import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
