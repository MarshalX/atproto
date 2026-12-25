#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = None


ErrorName: te.TypeAlias = t.Literal['InvalidToken', 'ExpiredToken']


Main: te.Final['method.Procedure[ServerParams, None, None]'] = method.Procedure(
    nsid='com.atproto.server.deleteSession',
    params=ServerParams,
    errors=('InvalidToken', 'ExpiredToken'),
)
