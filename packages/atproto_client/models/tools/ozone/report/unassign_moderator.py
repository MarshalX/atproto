#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.report.unassignModerator`."""

    report_id: int  #: The ID of the report to unassign.


class DataDict(t.TypedDict):
    report_id: int  #: The ID of the report to unassign.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.report._unassign_moderator import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
