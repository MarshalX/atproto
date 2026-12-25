#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
    from atproto_client.models.unknown_type import UnknownType
from atproto_client.models import base, unknown_union


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.moderation.createReport`."""

    reason_type: (
        'models.ComAtprotoModerationDefs.ReasonType'  #: Indicates the broad category of violation the report is for.
    )
    subject: unknown_union.OpenUnion[
        t.Union['models.ComAtprotoAdminDefs.RepoRef', 'models.ComAtprotoRepoStrongRef.Main']
    ]  #: Subject.
    mod_tool: t.Optional['models.ComAtprotoModerationCreateReport.ModTool'] = None  #: Mod tool.
    reason: te.Annotated[
        t.Optional[str], Field(max_length=20000), strict_lexicon.StringLength(max_bytes=20000, max_graphemes=2000)
    ] = None  #: Additional context about the content and violation.


class DataDict(t.TypedDict):
    reason_type: (
        'models.ComAtprotoModerationDefs.ReasonType'  #: Indicates the broad category of violation the report is for.
    )
    subject: unknown_union.OpenUnion[
        t.Union['models.ComAtprotoAdminDefs.RepoRef', 'models.ComAtprotoRepoStrongRef.Main']
    ]  #: Subject.
    mod_tool: te.NotRequired[t.Optional['models.ComAtprotoModerationCreateReport.ModTool']]  #: Mod tool.
    reason: te.NotRequired[t.Optional[str]]  #: Additional context about the content and violation.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.moderation.createReport`."""

    created_at: string_formats.DateTime  #: Created at.
    id: int  #: Id.
    reason_type: 'models.ComAtprotoModerationDefs.ReasonType'  #: Reason type.
    reported_by: string_formats.Did  #: Reported by.
    subject: unknown_union.OpenUnion[
        t.Union['models.ComAtprotoAdminDefs.RepoRef', 'models.ComAtprotoRepoStrongRef.Main']
    ]  #: Subject.
    reason: te.Annotated[
        t.Optional[str], Field(max_length=20000), strict_lexicon.StringLength(max_bytes=20000, max_graphemes=2000)
    ] = None  #: Reason.


class ModTool(base.ModelBase):
    """Definition model for :obj:`com.atproto.moderation.createReport`. Moderation tool information for tracing the source of the action."""

    name: str  #: Name/identifier of the source (e.g., 'bsky-app/android', 'bsky-web/chrome').
    meta: t.Optional['UnknownType'] = None  #: Additional arbitrary metadata about the source.

    py_type: t.Literal['com.atproto.moderation.createReport#modTool'] = Field(
        default='com.atproto.moderation.createReport#modTool', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.moderation._create_report import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
