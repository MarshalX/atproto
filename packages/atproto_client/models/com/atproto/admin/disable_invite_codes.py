#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.admin.disableInviteCodes`."""

    accounts: t.Optional[t.List[str]] = None  #: Accounts.
    codes: t.Optional[t.List[str]] = None  #: Codes.


class DataDict(t.TypedDict):
    accounts: te.NotRequired[t.Optional[t.List[str]]]  #: Accounts.
    codes: te.NotRequired[t.Optional[t.List[str]]]  #: Codes.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.admin._disable_invite_codes import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
