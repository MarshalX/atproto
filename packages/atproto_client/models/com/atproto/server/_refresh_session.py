#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.com.atproto.server.refresh_session import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = None


ErrorName: te.TypeAlias = t.Literal['AccountTakedown', 'InvalidToken', 'ExpiredToken']


Main: te.Final['method.Procedure[ServerParams, None, Response]'] = method.Procedure(
    nsid='com.atproto.server.refreshSession',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('AccountTakedown', 'InvalidToken', 'ExpiredToken'),
)
