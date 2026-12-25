#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.com.atproto.server.create_app_password import AppPassword, Data

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal['AccountTakedown']


Main: te.Final['method.Procedure[ServerParams, ServerData, AppPassword]'] = method.Procedure(
    nsid='com.atproto.server.createAppPassword',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=AppPassword,
    output_encoding='application/json',
    errors=('AccountTakedown',),
)
