#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client.models.unknown_type import UnknownInputType
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.identity.submitPlcOperation`."""

    operation: 'UnknownInputType'  #: Operation.


class DataDict(t.TypedDict):
    operation: 'UnknownInputType'  #: Operation.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.identity._submit_plc_operation import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
