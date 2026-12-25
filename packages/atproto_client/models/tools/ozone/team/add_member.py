#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.team.addMember`."""

    did: string_formats.Did  #: Did.
    role: t.Union[
        'models.ToolsOzoneTeamDefs.RoleAdmin',
        'models.ToolsOzoneTeamDefs.RoleModerator',
        'models.ToolsOzoneTeamDefs.RoleVerifier',
        'models.ToolsOzoneTeamDefs.RoleTriage',
        str,
    ]  #: Role.


class DataDict(t.TypedDict):
    did: string_formats.Did  #: Did.
    role: t.Union[
        'models.ToolsOzoneTeamDefs.RoleAdmin',
        'models.ToolsOzoneTeamDefs.RoleModerator',
        'models.ToolsOzoneTeamDefs.RoleVerifier',
        'models.ToolsOzoneTeamDefs.RoleTriage',
        str,
    ]  #: Role.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.team._add_member import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
