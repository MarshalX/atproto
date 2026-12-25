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
from atproto_client.models.tools.ozone.verification.list_verifications import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.verification.listVerifications`."""

    created_after: t.Optional[string_formats.DateTime] = None  #: Filter to verifications created after this timestamp.
    created_before: t.Optional[string_formats.DateTime] = (
        None  #: Filter to verifications created before this timestamp.
    )
    cursor: t.Optional[str] = None  #: Pagination cursor.
    is_revoked: t.Optional[bool] = None  #: Filter to verifications that are revoked or not. By default, includes both.
    issuers: te.Annotated[t.Optional[t.List[string_formats.Did]], Field(max_length=100)] = (
        None  #: Filter to verifications from specific issuers.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Maximum number of results to return.
    sort_direction: t.Literal['asc', 'desc'] = 'desc'  #: Sort direction for creation date.
    subjects: te.Annotated[t.Optional[t.List[string_formats.Did]], Field(max_length=100)] = (
        None  #: Filter to specific verified DIDs.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.verification.listVerifications',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
