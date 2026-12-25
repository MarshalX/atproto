#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models
from atproto_client.models.tools.ozone.moderation.get_repo import Params

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['RepoNotFound']


Main: te.Final['method.Query[ServerParams, models.ToolsOzoneModerationDefs.RepoViewDetail]'] = method.Query(
    nsid='tools.ozone.moderation.getRepo',
    params=ServerParams,
    output_ref=method.Lazy(lambda: models.ToolsOzoneModerationDefs.RepoViewDetail),
    output_encoding='application/json',
    errors=('RepoNotFound',),
)
