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
    """Parameters model for :obj:`com.atproto.sync.listReposByCollection`."""

    collection: string_formats.Nsid  #: Collection.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=2000)] = (
        None  #: Maximum size of response set. Recommend setting a large maximum (1000+) when enumerating large DID lists.
    )


class ParamsDict(t.TypedDict):
    collection: string_formats.Nsid  #: Collection.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    limit: te.NotRequired[
        t.Optional[int]
    ]  #: Maximum size of response set. Recommend setting a large maximum (1000+) when enumerating large DID lists.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.sync.listReposByCollection`."""

    repos: t.List['models.ComAtprotoSyncListReposByCollection.Repo']  #: Repos.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(self) -> t.List['models.ComAtprotoSyncListReposByCollection.Repo']:
        """Get the items of this page."""
        return self.repos


class Repo(base.ModelBase):
    """Definition model for :obj:`com.atproto.sync.listReposByCollection`."""

    did: string_formats.Did  #: Did.

    py_type: t.Literal['com.atproto.sync.listReposByCollection#repo'] = Field(
        default='com.atproto.sync.listReposByCollection#repo', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.sync._list_repos_by_collection import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
