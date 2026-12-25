#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.report.refreshStats`."""

    end_date: str  #: End date for recomputation, inclusive (YYYY-MM-DD).
    start_date: str  #: Start date for recomputation, inclusive (YYYY-MM-DD).
    queue_ids: t.Optional[t.List[int]] = None  #: Optional list of queue IDs to recompute. Omit to recompute all groups.


class DataDict(t.TypedDict):
    end_date: str  #: End date for recomputation, inclusive (YYYY-MM-DD).
    start_date: str  #: Start date for recomputation, inclusive (YYYY-MM-DD).
    queue_ids: te.NotRequired[
        t.Optional[t.List[int]]
    ]  #: Optional list of queue IDs to recompute. Omit to recompute all groups.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.report.refreshStats`."""


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.report._refresh_stats import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
