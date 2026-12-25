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
from atproto_client.models.app.bsky.feed.search_posts_v2 import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.searchPostsV2`."""

    all_time: t.Optional[bool] = None  #: Search the full index instead of the recent-post window.
    authors: t.Optional[t.List[string_formats.AtIdentifier]] = (
        None  #: Include posts by any of these authors. Handles are resolved to DIDs before searching.
    )
    cursor: t.Optional[str] = None  #: Optional pagination cursor.
    domains: t.Optional[t.List[str]] = None  #: Include posts that link to any of these domains.
    embedded_at_uris: t.Optional[t.List[string_formats.AtUri]] = None  #: Include posts that embed any of these AT URIs.
    exclude_authors: t.Optional[t.List[string_formats.AtIdentifier]] = (
        None  #: Exclude posts by any of these authors. Handles are resolved to DIDs before searching.
    )
    exclude_domains: t.Optional[t.List[str]] = None  #: Exclude posts that link to any of these domains.
    exclude_embedded_at_uris: t.Optional[t.List[string_formats.AtUri]] = (
        None  #: Exclude posts that embed any of these AT URIs.
    )
    exclude_hashtags: t.Optional[
        t.List[te.Annotated[str, Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)]]
    ] = None  #: Exclude posts tagged with any of these hashtags. Do not include the hash (#) prefix.
    exclude_languages: t.Optional[t.List[string_formats.Language]] = (
        None  #: Exclude posts whose language matches any of these language codes.
    )
    exclude_mentions: t.Optional[t.List[string_formats.AtIdentifier]] = (
        None  #: Exclude posts that mention any of these accounts. Handles are resolved to DIDs before searching.
    )
    exclude_replies: t.Optional[bool] = None  #: Exclude replies from results. Mutually exclusive with repliesOnly.
    exclude_urls: t.Optional[t.List[string_formats.Uri]] = None  #: Exclude posts that link to any of these URLs.
    following: t.Optional[bool] = None  #: Include only posts from accounts followed by the viewer.
    has_media: t.Optional[bool] = None  #: Include only posts with media.
    has_video: t.Optional[bool] = None  #: Include only posts with video.
    hashtags: t.Optional[
        t.List[te.Annotated[str, Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)]]
    ] = None  #: Include posts tagged with any of these hashtags. Do not include the hash (#) prefix.
    languages: t.Optional[t.List[string_formats.Language]] = (
        None  #: Include posts whose language matches any of these language codes.
    )
    limit: int = Field(default=25, ge=1, le=100)  #: Maximum number of results to return.
    mentions: t.Optional[t.List[string_formats.AtIdentifier]] = (
        None  #: Include posts that mention any of these accounts. Handles are resolved to DIDs before searching.
    )
    query: t.Optional[str] = None  #: Search query string. A query or at least one filter is required.
    query_language: t.Optional[t.Union[t.Literal['ja', 'zh', 'ko', 'th', 'ar'], str]] = (
        None  #: Language analyzer hint for the query text. If unset, the server auto-detects when possible.
    )
    replies_only: t.Optional[bool] = None  #: Include only replies. Mutually exclusive with excludeReplies.
    reply_parent_uri: t.Optional[string_formats.AtUri] = None  #: Include only direct replies to this parent post URI.
    since: t.Optional[str] = (
        None  #: Include posts indexed at or after this timestamp. Can be a datetime, or just an ISO date (YYYY-MM-DD).
    )
    sort: t.Optional[t.Union[t.Literal['recent', 'top'], str]] = (
        None  #: Ranking order for results. 'recent' sorts by recency; 'top' uses search ranking.
    )
    thread_root_uri: t.Optional[string_formats.AtUri] = (
        None  #: Include only posts in the thread rooted at this post URI.
    )
    topics: t.Optional[
        t.List[
            te.Annotated[
                str,
                Field(min_length=1, max_length=1000),
                strict_lexicon.StringLength(max_bytes=1000, max_graphemes=100),
            ]
        ]
    ] = None  #: Include posts whose declared topic matches any of these values.
    until: t.Optional[str] = (
        None  #: Include posts indexed before this timestamp. Defaults to the current time. Can be a datetime, or just an ISO date (YYYY-MM-DD).
    )
    urls: t.Optional[t.List[string_formats.Uri]] = None  #: Include posts that link to any of these URLs.


ErrorName: te.TypeAlias = t.Literal['BadQueryString']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.feed.searchPostsV2',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('BadQueryString',),
)
