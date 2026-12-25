#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.identity.updateHandle`."""

    handle: string_formats.Handle  #: The new handle.


class DataDict(t.TypedDict):
    handle: string_formats.Handle  #: The new handle.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.identity._update_handle import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
