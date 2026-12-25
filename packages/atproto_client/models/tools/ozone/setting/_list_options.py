#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, string_formats
from atproto_client.models.tools.ozone.setting.list_options import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.setting.listOptions`."""

    cursor: t.Optional[str] = None  #: Cursor.
    keys: te.Annotated[t.Optional[t.List[string_formats.Nsid]], Field(max_length=100)] = (
        None  #: Filter for only the specified keys. Ignored if prefix is provided.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    prefix: t.Optional[str] = None  #: Filter keys by prefix.
    scope: t.Union[t.Literal['instance', 'personal'], str] = 'instance'  #: Scope.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.setting.listOptions',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
