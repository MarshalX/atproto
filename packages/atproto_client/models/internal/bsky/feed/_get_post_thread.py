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
from atproto_client.models.internal.bsky.feed.get_post_thread import Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.feed.getPostThread`."""

    uri: string_formats.AtUri  #: Reference (AT-URI) to post record.
    depth: int = Field(default=6, ge=0, le=1000)  #: How many levels of reply depth should be included in response.
    moderation_options: t.Optional['models.InternalBskyModerationDefs.ModerationOptions'] = None  #: Moderation options.
    parent_height: int = Field(
        default=80, ge=0, le=1000
    )  #: How many levels of parent (and grandparent, etc) post to include.


ErrorName: te.TypeAlias = t.Literal['NotFound']


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='internal.bsky.feed.getPostThread',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=('NotFound',),
)
