#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import base, models_loader, string_formats


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.sync.getRecord`."""

    collection: string_formats.Nsid  #: Collection.
    did: string_formats.Did  #: The DID of the repo.
    rkey: string_formats.RecordKey  #: Record Key.


class ParamsDict(t.TypedDict):
    collection: string_formats.Nsid  #: Collection.
    did: string_formats.Did  #: The DID of the repo.
    rkey: string_formats.RecordKey  #: Record Key.


#: Response raw data type.
Response: te.TypeAlias = bytes


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.sync._get_record import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
