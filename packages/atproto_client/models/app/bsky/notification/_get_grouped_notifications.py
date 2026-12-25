#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, strict_lexicon
from atproto_client.models.app.bsky.notification.get_grouped_notifications import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.notification.getGroupedNotifications`."""

    cursor: te.Annotated[t.Optional[str], Field(max_length=1024), strict_lexicon.StringLength(max_bytes=1024)] = (
        None  #: Cursor.
    )
    feed: te.Annotated[
        t.Union[t.Literal['all', 'people-i-follow', 'conversations', 'followers', 'activity'], str],
        Field(max_length=32),
        strict_lexicon.StringLength(max_bytes=32),
    ] = 'all'  #: Which notification feed to return. Grouping behavior varies by feed: notifications about follows might be grouped in 'all' and ungrouped (or rather, in single-item groups) in 'followers'.
    limit: int = Field(default=30, ge=1, le=50)  #: Maximum number of groups to return.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.notification.getGroupedNotifications',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
