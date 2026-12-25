#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from pydantic import Field

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.set.addValues`."""

    name: str  #: Name of the set to add values to.
    values: t.List[str] = Field(min_length=1, max_length=1000)  #: Array of string values to add to the set.


class DataDict(t.TypedDict):
    name: str  #: Name of the set to add values to.
    values: t.List[str]  #: Array of string values to add to the set.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.set._add_values import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
