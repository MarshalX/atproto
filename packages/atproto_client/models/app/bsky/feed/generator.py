#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
    from atproto_client.models.blob_ref import BlobRef
from atproto_client.models import base, unknown_union


class Record(base.RecordModelBase):
    """Record model for :obj:`app.bsky.feed.generator`."""

    created_at: string_formats.DateTime  #: Created at.
    did: string_formats.Did  #: Did.
    display_name: te.Annotated[
        str, Field(max_length=240), strict_lexicon.StringLength(max_bytes=240, max_graphemes=24)
    ]  #: Display name.
    accepts_interactions: t.Optional[bool] = (
        None  #: Declaration that a feed accepts feedback interactions from a client through app.bsky.feed.sendInteractions.
    )
    avatar: te.Annotated[
        t.Optional['BlobRef'], strict_lexicon.Blob(accept=('image/png', 'image/jpeg'), max_size=1000000)
    ] = None  #: Avatar.
    content_mode: t.Optional[
        t.Union['models.AppBskyFeedDefs.ContentModeUnspecified', 'models.AppBskyFeedDefs.ContentModeVideo', str]
    ] = None  #: Content mode.
    description: te.Annotated[
        t.Optional[str], Field(max_length=3000), strict_lexicon.StringLength(max_bytes=3000, max_graphemes=300)
    ] = None  #: Description.
    description_facets: t.Optional[t.List['models.AppBskyRichtextFacet.Main']] = None  #: Description facets.
    labels: t.Optional[unknown_union.OpenUnion['models.ComAtprotoLabelDefs.SelfLabels']] = None  #: Self-label values.

    py_type: t.Literal['app.bsky.feed.generator'] = Field(default='app.bsky.feed.generator', alias='$type', frozen=True)


class GetRecordResponse(base.SugarResponseModelBase):
    """Get record response for :obj:`models.AppBskyFeedGenerator.Record`."""

    uri: str  #: The URI of the record.
    value: 'models.AppBskyFeedGenerator.Record'  #: The record.
    cid: t.Optional[str] = None  #: The CID of the record.


class ListRecordsResponse(base.SugarResponseModelBase):
    """List records response for :obj:`models.AppBskyFeedGenerator.Record`."""

    records: t.Dict[str, 'models.AppBskyFeedGenerator.Record']  #: Map of URIs to records.
    cursor: t.Optional[str] = None  #: Next page cursor.


class CreateRecordResponse(base.SugarResponseModelBase):
    """Create record response for :obj:`models.AppBskyFeedGenerator.Record`."""

    uri: str  #: The URI of the record.
    cid: str  #: The CID of the record.
