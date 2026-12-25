#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.admin.enableAccountInvites`."""

    account: string_formats.Did  #: Account.
    note: t.Optional[str] = None  #: Optional reason for enabled invites.


class DataDict(t.TypedDict):
    account: string_formats.Did  #: Account.
    note: te.NotRequired[t.Optional[str]]  #: Optional reason for enabled invites.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.admin._enable_account_invites import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
