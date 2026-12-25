#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client import models
from atproto_client.models import base, strict_lexicon, string_formats

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


class ServerData(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.safelink.updateRule`."""

    action: 'models.ToolsOzoneSafelinkDefs.ActionType'  #: Action.
    pattern: 'models.ToolsOzoneSafelinkDefs.PatternType'  #: Pattern.
    reason: 'models.ToolsOzoneSafelinkDefs.ReasonType'  #: Reason.
    url: str  #: The URL or domain to update the rule for.
    comment: t.Optional[str] = None  #: Optional comment about the update.
    created_by: t.Optional[string_formats.Did] = (
        None  #: Optional DID to credit as the creator. Only respected for admin_token authentication.
    )
    source: te.Annotated[str, Field(max_length=128), strict_lexicon.StringLength(max_bytes=128)] = (
        'ozone/default'  #: Source of the rule to update.
    )


ErrorName: te.TypeAlias = t.Literal['RuleNotFound', 'RuleSourceConflict']


Main: te.Final['method.Procedure[ServerParams, ServerData, models.ToolsOzoneSafelinkDefs.Event]'] = method.Procedure(
    nsid='tools.ozone.safelink.updateRule',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=method.Lazy(lambda: models.ToolsOzoneSafelinkDefs.Event),
    output_encoding='application/json',
    errors=('RuleNotFound', 'RuleSourceConflict'),
)
