#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.admin.updateAccountSigningKey`."""

    did: string_formats.Did  #: Did.
    signing_key: string_formats.Did  #: Did-key formatted public key.


class DataDict(t.TypedDict):
    did: string_formats.Did  #: Did.
    signing_key: string_formats.Did  #: Did-key formatted public key.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.admin._update_account_signing_key import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
