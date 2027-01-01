#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client import models  # noqa: TC001
from atproto_client.models import base, string_formats
from atproto_client.models.internal.bsky.feed.get_quotes import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.feed.getQuotes`."""

    uri: string_formats.AtUri  #: Reference (AT-URI) of post record.
    cid: t.Optional[string_formats.Cid] = (
        None  #: If supplied, filters to quotes of specific version (by CID) of the post record.
    )
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=200)  #: Limit.
    moderation_options: t.Optional['models.InternalBskyModerationDefs.ModerationOptions'] = None  #: Moderation options.
    sort: t.Optional[t.Union[t.Literal['latest', 'top'], str]] = (
        None  #: Ordering of results. 'latest' (default when unset) is newest first; 'top' orders quotes by their like count.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='internal.bsky.feed.getQuotes',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
)
