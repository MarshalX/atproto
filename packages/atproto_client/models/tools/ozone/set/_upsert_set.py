#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = None


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Procedure[ServerParams, models.ToolsOzoneSetDefs.Set, models.ToolsOzoneSetDefs.SetView]'] = (
    method.Procedure(
        nsid='tools.ozone.set.upsertSet',
        params=ServerParams,
        input_ref=method.Lazy(lambda: models.ToolsOzoneSetDefs.Set),
        input_encoding='application/json',
        output_ref=method.Lazy(lambda: models.ToolsOzoneSetDefs.SetView),
        output_encoding='application/json',
    )
)
