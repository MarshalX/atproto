#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.queue.createQueue`."""

    name: str  #: Display name for the queue (must be unique).
    account_tags: te.Annotated[t.Optional[t.List[te.Annotated[str, Field(min_length=1)]]], Field(max_length=25)] = (
        None  #: Match any of these tags on the account that is being reported against.
    )
    collection: t.Optional[string_formats.Nsid] = (
        None  #: Collection name for record subjects. Omit to accept every collection.
    )
    description: t.Optional[str] = None  #: Optional description of the queue.
    recommended_labels: t.Optional[t.List[str]] = (
        None  #: Labels to recommend for this queue and use as fallback appeal routing mappings.
    )
    recommended_policies: t.Optional[t.List[str]] = (
        None  #: Policy keys to recommend when actioning reports in this queue.
    )
    report_types: t.Optional[t.List[str]] = None  #: Report reason types (fully qualified NSIDs).
    reporter_tags: te.Annotated[t.Optional[t.List[te.Annotated[str, Field(min_length=1)]]], Field(max_length=25)] = (
        None  #: Match any listed tag on the account submitting the report.
    )
    strict_access: t.Optional[bool] = (
        None  #: Admins can always list this queue and browse its reports. Other roles require an active queue assignment. Individual report and moderation event access is unchanged.
    )
    subject_types: t.Optional[t.List[t.Union[t.Literal['account', 'record', 'message', 'conversation'], str]]] = (
        None  #: Subject types this queue accepts.
    )


class DataDict(t.TypedDict):
    name: str  #: Display name for the queue (must be unique).
    account_tags: te.NotRequired[
        t.Optional[t.List[te.Annotated[str, Field(min_length=1)]]]
    ]  #: Match any of these tags on the account that is being reported against.
    collection: te.NotRequired[
        t.Optional[string_formats.Nsid]
    ]  #: Collection name for record subjects. Omit to accept every collection.
    description: te.NotRequired[t.Optional[str]]  #: Optional description of the queue.
    recommended_labels: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: Labels to recommend for this queue and use as fallback appeal routing mappings.
    recommended_policies: te.NotRequired[
        t.Optional[t.List[str]]
    ]  #: Policy keys to recommend when actioning reports in this queue.
    report_types: te.NotRequired[t.Optional[t.List[str]]]  #: Report reason types (fully qualified NSIDs).
    reporter_tags: te.NotRequired[
        t.Optional[t.List[te.Annotated[str, Field(min_length=1)]]]
    ]  #: Match any listed tag on the account submitting the report.
    strict_access: te.NotRequired[
        t.Optional[bool]
    ]  #: Admins can always list this queue and browse its reports. Other roles require an active queue assignment. Individual report and moderation event access is unchanged.
    subject_types: te.NotRequired[
        t.Optional[t.List[t.Union[t.Literal['account', 'record', 'message', 'conversation'], str]]]
    ]  #: Subject types this queue accepts.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.queue.createQueue`."""

    queue: 'models.ToolsOzoneQueueDefs.QueueView'  #: Queue.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.queue._create_queue import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
