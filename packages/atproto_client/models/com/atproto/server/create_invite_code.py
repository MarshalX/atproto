#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.server.createInviteCode`."""

    use_count: int  #: Use count.
    for_account: t.Optional[string_formats.Did] = None  #: For account.


class DataDict(t.TypedDict):
    use_count: int  #: Use count.
    for_account: te.NotRequired[t.Optional[string_formats.Did]]  #: For account.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.server.createInviteCode`."""

    code: str  #: Code.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.server._create_invite_code import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
