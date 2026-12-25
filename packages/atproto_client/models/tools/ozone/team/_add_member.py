#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models
from atproto_client.models.tools.ozone.team.add_member import Data

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal['MemberAlreadyExists']


Main: te.Final['method.Procedure[ServerParams, ServerData, models.ToolsOzoneTeamDefs.Member]'] = method.Procedure(
    nsid='tools.ozone.team.addMember',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=method.Lazy(lambda: models.ToolsOzoneTeamDefs.Member),
    output_encoding='application/json',
    errors=('MemberAlreadyExists',),
)
