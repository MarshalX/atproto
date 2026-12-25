#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.getQuotes`."""

    uri: string_formats.AtUri  #: Reference (AT-URI) of post record.
    cid: t.Optional[string_formats.Cid] = (
        None  #: If supplied, filters to quotes of specific version (by CID) of the post record.
    )
    cursor: t.Optional[str] = None  #: Cursor.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.
    sort: t.Optional[t.Union[t.Literal['latest', 'top'], str]] = (
        None  #: Ordering of results. 'latest' (default when unset) is newest first; 'top' orders quotes by their like count.
    )


class ParamsDict(t.TypedDict):
    uri: string_formats.AtUri  #: Reference (AT-URI) of post record.
    cid: te.NotRequired[
        t.Optional[string_formats.Cid]
    ]  #: If supplied, filters to quotes of specific version (by CID) of the post record.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.
    sort: te.NotRequired[
        t.Optional[t.Union[t.Literal['latest', 'top'], str]]
    ]  #: Ordering of results. 'latest' (default when unset) is newest first; 'top' orders quotes by their like count.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.feed.getQuotes`."""

    posts: t.List['models.AppBskyFeedDefs.PostView']  #: Posts.
    uri: string_formats.AtUri  #: Uri.
    cid: t.Optional[string_formats.Cid] = None  #: Cid.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(self) -> t.List['models.AppBskyFeedDefs.PostView']:
        """Get the items of this page."""
        return self.posts


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.feed._get_quotes import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
