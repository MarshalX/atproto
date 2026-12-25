#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.queue.updateQueue`."""

    queue_id: int  #: ID of the queue to update.
    description: t.Optional[str] = None  #: Optional description of the queue.
    enabled: t.Optional[bool] = None  #: Enable or disable the queue.
    name: t.Optional[str] = None  #: New display name for the queue.
    recommended_labels: t.Optional[t.List[str]] = (
        None  #: Labels to recommend for this queue and use as fallback appeal routing mappings.
    )
    recommended_policies: t.Optional[t.List[str]] = (
        None  #: Policy keys to recommend when actioning reports in this queue.
    )
    strict_access: t.Optional[bool] = (
        None  #: Admins can always list this queue and browse its reports. Other roles require an active queue assignment. Individual report and moderation event access is unchanged.
    )


class DataDict(t.TypedDict):
    queue_id: int  #: ID of the queue to update.
    description: te.NotRequired[t.Optional[str]]  #: Optional description of the queue.
    enabled: te.NotRequired[t.Optional[bool]]  #: Enable or disable the queue.
    name: te.NotRequired[t.Optional[str]]  #: New display name for the queue.
    recommended_labels: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: Labels to recommend for this queue and use as fallback appeal routing mappings.
    recommended_policies: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: Policy keys to recommend when actioning reports in this queue.
    strict_access: te.NotRequired[
        t.Optional[bool]
    ]  #: Admins can always list this queue and browse its reports. Other roles require an active queue assignment. Individual report and moderation event access is unchanged.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.queue.updateQueue`."""

    queue: 'models.ToolsOzoneQueueDefs.QueueView'  #: Queue.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.queue._update_queue import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
