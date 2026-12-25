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
    """Parameters model for :obj:`app.bsky.graph.getStarterPack`."""

    starter_pack: string_formats.AtUri  #: Reference (AT-URI) of the starter pack record.


class ParamsDict(t.TypedDict):
    starter_pack: string_formats.AtUri  #: Reference (AT-URI) of the starter pack record.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.graph.getStarterPack`."""

    starter_pack: 'models.AppBskyGraphDefs.StarterPackView'  #: Starter pack.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.graph._get_starter_pack import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
