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
    """Parameters model for :obj:`tools.ozone.moderation.getReporterStats`."""

    dids: t.List[string_formats.Did] = Field(max_length=100)  #: Dids.


class ParamsDict(t.TypedDict):
    dids: t.List[string_formats.Did]  #: Dids.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.moderation.getReporterStats`."""

    stats: t.List['models.ToolsOzoneModerationDefs.ReporterStats']  #: Stats.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.moderation._get_reporter_stats import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
