#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, strict_lexicon, string_formats
from atproto_client.models.app.bsky.unspecced.search_posts_skeleton import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.unspecced.searchPostsSkeleton`."""

    q: str  #: Search query string; syntax, phrase, boolean, and faceting is unspecified, but Lucene query syntax is recommended.
    author: t.Optional[string_formats.AtIdentifier] = (
        None  #: Filter to posts by the given account. Handles are resolved to DID before query-time.
    )
    cursor: t.Optional[str] = (
        None  #: Optional pagination mechanism; may not necessarily allow scrolling through entire result set.
    )
    domain: t.Optional[str] = (
        None  #: Filter to posts with URLs (facet links or embeds) linking to the given domain (hostname). Server may apply hostname normalization.
    )
    lang: t.Optional[string_formats.Language] = (
        None  #: Filter to posts in the given language. Expected to be based on post language field, though server may override language detection.
    )
    limit: int = Field(default=25, ge=1, le=100)  #: Limit.
    mentions: t.Optional[string_formats.AtIdentifier] = (
        None  #: Filter to posts which mention the given account. Handles are resolved to DID before query-time. Only matches rich-text facet mentions.
    )
    since: t.Optional[str] = (
        None  #: Filter results for posts after the indicated datetime (inclusive). Expected to use 'sortAt' timestamp, which may not match 'createdAt'. Can be a datetime, or just an ISO date (YYYY-MM-DD).
    )
    sort: t.Union[t.Literal['top', 'latest'], str] = 'latest'  #: Specifies the ranking order of results.
    tag: t.Optional[
        t.List[te.Annotated[str, Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)]]
    ] = None  #: Filter to posts with the given tag (hashtag), based on rich-text facet or tag field. Do not include the hash (#) prefix. Multiple tags can be specified, with 'AND' matching.
    until: t.Optional[str] = (
        None  #: Filter results for posts before the indicated datetime (not inclusive). Expected to use 'sortAt' timestamp, which may not match 'createdAt'. Can be a datetime, or just an ISO date (YYY-MM-DD).
    )
    url: t.Optional[string_formats.Uri] = (
        None  #: Filter to posts with links (facet links or embeds) pointing to this URL. Server may apply URL normalization or fuzzy matching.
    )
    viewer: t.Optional[string_formats.Did] = (
        None  #: DID of the account making the request (not included for public/unauthenticated queries). Used for 'from:me' queries.
    )


ErrorName: te.TypeAlias = t.Literal['BadQueryString']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.unspecced.searchPostsSkeleton',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('BadQueryString',),
)
