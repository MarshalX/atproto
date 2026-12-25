#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base
from atproto_client.models.tools.ozone.queue.list_queues import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.queue.listQueues`."""

    collection: t.Optional[str] = None  #: Filter queues by collection name (e.g. 'app.bsky.feed.post').
    cursor: t.Optional[str] = None  #: Cursor.
    enabled: t.Optional[bool] = None  #: Filter by enabled status. If not specified, returns all queues.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    report_types: te.Annotated[t.Optional[t.List[str]], Field(max_length=10)] = (
        None  #: Filter queues that handle any of these report reason types.
    )
    subject_type: t.Optional[str] = (
        None  #: Filter queues that handle this subject type ('account', 'record', 'message', or 'conversation').
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.queue.listQueues',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
