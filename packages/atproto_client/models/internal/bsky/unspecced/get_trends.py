#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.unspecced.getTrends`."""

    limit: te.Annotated[t.Optional[int], Field(ge=1, le=25)] = None  #: Limit.


class DataDict(t.TypedDict):
    limit: te.NotRequired[t.Optional[int]]  #: Limit.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`internal.bsky.unspecced.getTrends`."""

    trends: t.List['models.AppBskyUnspeccedDefs.TrendView']  #: Trends.
    rec_id_str: t.Optional[str] = None  #: Snowflake for this recommendation, use when submitting recommendation events.


if t.TYPE_CHECKING:
    from atproto_client.models.internal.bsky.unspecced._get_trends import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
