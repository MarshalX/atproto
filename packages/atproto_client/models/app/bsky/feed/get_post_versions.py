#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.feed.getPostVersions`."""

    uri: string_formats.AtUri  #: Reference (AT-URI) of post record.


class ParamsDict(t.TypedDict):
    uri: string_formats.AtUri  #: Reference (AT-URI) of post record.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.feed.getPostVersions`."""

    uri: string_formats.AtUri  #: Uri.
    versions: t.List[
        'models.AppBskyFeedDefs.PostView'
    ]  #: Versions of the post, newest first. Includes the current version, so an unedited post has a single entry. Each view describes the version at its CID: counts and viewer state are scoped to that CID, editedAt is when that version was indexed (absent on the original), and indexedAt is the original post's.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.feed._get_post_versions import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
