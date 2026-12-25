#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, bytes_type, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.space.notifyRepoUpdate`."""

    data: bytes_type.BytesType  #: SHA-256 digest of the repo's LtHash state.
    repo: string_formats.Did  #: Repo.
    repo_rev: string_formats.Tid  #: Repo rev.
    space: string_formats.SpaceRef  #: Space.


class DataDict(t.TypedDict):
    data: bytes_type.BytesType  #: SHA-256 digest of the repo's LtHash state.
    repo: string_formats.Did  #: Repo.
    repo_rev: string_formats.Tid  #: Repo rev.
    space: string_formats.SpaceRef  #: Space.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.space._notify_repo_update import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
