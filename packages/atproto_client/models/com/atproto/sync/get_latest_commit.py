#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader, string_formats


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.sync.getLatestCommit`."""

    did: string_formats.Did  #: The DID of the repo.


class ParamsDict(t.TypedDict):
    did: string_formats.Did  #: The DID of the repo.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.sync.getLatestCommit`."""

    cid: string_formats.Cid  #: Cid.
    rev: string_formats.Tid  #: Rev.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.sync._get_latest_commit import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
