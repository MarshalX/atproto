#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models
from atproto_client.models.tools.ozone.moderation.emit_event import Data

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal['SubjectHasAction', 'DuplicateExternalId']


Main: te.Final['method.Procedure[ServerParams, ServerData, models.ToolsOzoneModerationDefs.ModEventView]'] = (
    method.Procedure(
        nsid='tools.ozone.moderation.emitEvent',
        params=ServerParams,
        input_ref=ServerData,
        input_encoding='application/json',
        output_ref=method.Lazy(lambda: models.ToolsOzoneModerationDefs.ModEventView),
        output_encoding='application/json',
        errors=('SubjectHasAction', 'DuplicateExternalId'),
    )
)
