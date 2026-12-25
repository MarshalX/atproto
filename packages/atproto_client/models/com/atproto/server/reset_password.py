#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.server.resetPassword`."""

    password: str  #: Password.
    token: str  #: Token.


class DataDict(t.TypedDict):
    password: str  #: Password.
    token: str  #: Token.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.server._reset_password import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
