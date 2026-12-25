#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`chat.bsky.convo.listConvos`."""

    cursor: t.Optional[str] = None  #: Cursor.
    kind: t.Optional[t.Union[t.Literal['direct', 'group'], str]] = None  #: Filter by conversation kind.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.
    lock_status: t.Optional[t.Union[t.Literal['unlocked', 'locked', 'locked-permanently'], str]] = (
        None  #: Filter by conversation lock status. Values follow chat.bsky.convo.defs#convoLockStatus.
    )
    read_state: t.Optional[t.Union[t.Literal['unread'], str]] = None  #: Read state.
    status: t.Optional[t.Union[t.Literal['request', 'accepted'], str]] = (
        None  #: Filter convos by their status. It is discouraged to call with "request" and preferred to call chat.bsky.convo.listConvoRequests, which also includes group join requests made by the user.
    )


class ParamsDict(t.TypedDict):
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    kind: te.NotRequired[t.Optional[t.Union[t.Literal['direct', 'group'], str]]]  #: Filter by conversation kind.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.
    lock_status: te.NotRequired[
        t.Optional[t.Union[t.Literal['unlocked', 'locked', 'locked-permanently'], str]]
    ]  #: Filter by conversation lock status. Values follow chat.bsky.convo.defs#convoLockStatus.
    read_state: te.NotRequired[t.Optional[t.Union[t.Literal['unread'], str]]]  #: Read state.
    status: te.NotRequired[
        t.Optional[t.Union[t.Literal['request', 'accepted'], str]]
    ]  #: Filter convos by their status. It is discouraged to call with "request" and preferred to call chat.bsky.convo.listConvoRequests, which also includes group join requests made by the user.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`chat.bsky.convo.listConvos`."""

    convos: t.List['models.ChatBskyConvoDefs.ConvoView']  #: Convos.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(self) -> t.List['models.ChatBskyConvoDefs.ConvoView']:
        """Get the items of this page."""
        return self.convos


if t.TYPE_CHECKING:
    from atproto_client.models.chat.bsky.convo._list_convos import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
