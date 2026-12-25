#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.tools.ozone.moderation.cancel_scheduled_actions import CancellationResults, Data

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Procedure[ServerParams, ServerData, CancellationResults]'] = method.Procedure(
    nsid='tools.ozone.moderation.cancelScheduledActions',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=CancellationResults,
    output_encoding='application/json',
)
