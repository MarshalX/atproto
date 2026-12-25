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
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.safelink.updateRule`."""

    action: 'models.ToolsOzoneSafelinkDefs.ActionType'  #: Action.
    pattern: 'models.ToolsOzoneSafelinkDefs.PatternType'  #: Pattern.
    reason: 'models.ToolsOzoneSafelinkDefs.ReasonType'  #: Reason.
    url: str  #: The URL or domain to update the rule for.
    comment: t.Optional[str] = None  #: Optional comment about the update.
    created_by: t.Optional[string_formats.Did] = (
        None  #: Optional DID to credit as the creator. Only respected for admin_token authentication.
    )
    source: te.Annotated[t.Optional[str], Field(max_length=128), strict_lexicon.StringLength(max_bytes=128)] = (
        None  #: Source of the rule to update.
    )


class DataDict(t.TypedDict):
    action: 'models.ToolsOzoneSafelinkDefs.ActionType'  #: Action.
    pattern: 'models.ToolsOzoneSafelinkDefs.PatternType'  #: Pattern.
    reason: 'models.ToolsOzoneSafelinkDefs.ReasonType'  #: Reason.
    url: str  #: The URL or domain to update the rule for.
    comment: te.NotRequired[t.Optional[str]]  #: Optional comment about the update.
    created_by: te.NotRequired[
        t.Optional[string_formats.Did]
    ]  #: Optional DID to credit as the creator. Only respected for admin_token authentication.
    source: te.NotRequired[t.Optional[str]]  #: Source of the rule to update.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.safelink._update_rule import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
