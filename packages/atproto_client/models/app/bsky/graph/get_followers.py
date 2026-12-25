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
    """Parameters model for :obj:`app.bsky.graph.getFollowers`."""

    actor: string_formats.AtIdentifier  #: Actor.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.
    sort: t.Optional[t.Union[t.Literal['latest', 'top'], str]] = None  #: Sort.


class ParamsDict(t.TypedDict):
    actor: string_formats.AtIdentifier  #: Actor.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.
    sort: te.NotRequired[t.Optional[t.Union[t.Literal['latest', 'top'], str]]]  #: Sort.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.graph.getFollowers`."""

    followers: t.List['models.AppBskyActorDefs.ProfileView']  #: Followers.
    subject: 'models.AppBskyActorDefs.ProfileView'  #: Subject.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(self) -> t.List['models.AppBskyActorDefs.ProfileView']:
        """Get the items of this page."""
        return self.followers


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.graph._get_followers import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
