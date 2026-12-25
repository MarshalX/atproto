#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`tools.ozone.safelink.queryRules`."""

    actions: t.Optional[t.List[str]] = None  #: Filter by action types.
    created_by: t.Optional[string_formats.Did] = None  #: Filter by rule creator.
    cursor: t.Optional[str] = None  #: Cursor for pagination.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Maximum number of results to return.
    pattern_type: t.Optional[str] = None  #: Filter by pattern type.
    reason: t.Optional[str] = None  #: Filter by reason type.
    sort_direction: t.Optional[t.Union[t.Literal['asc', 'desc'], str]] = 'desc'  #: Sort direction.
    source: te.Annotated[t.Optional[str], Field(max_length=128), strict_lexicon.StringLength(max_bytes=128)] = (
        None  #: Filter by exact rule source. Omit to include all sources.
    )
    urls: t.Optional[t.List[str]] = None  #: Filter by specific URLs or domains.


class DataDict(t.TypedDict):
    actions: te.NotRequired[t.Optional[t.List[str]]]  #: Filter by action types.
    created_by: te.NotRequired[t.Optional[string_formats.Did]]  #: Filter by rule creator.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor for pagination.
    limit: te.NotRequired[t.Optional[int]]  #: Maximum number of results to return.
    pattern_type: te.NotRequired[t.Optional[str]]  #: Filter by pattern type.
    reason: te.NotRequired[t.Optional[str]]  #: Filter by reason type.
    sort_direction: te.NotRequired[t.Optional[t.Union[t.Literal['asc', 'desc'], str]]]  #: Sort direction.
    source: te.NotRequired[t.Optional[str]]  #: Filter by exact rule source. Omit to include all sources.
    urls: te.NotRequired[t.Optional[t.List[str]]]  #: Filter by specific URLs or domains.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.safelink.queryRules`."""

    rules: t.List['models.ToolsOzoneSafelinkDefs.UrlRule']  #: Rules.
    cursor: t.Optional[str] = None  #: Next cursor for pagination. Only present if there are more results.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.safelink._query_rules import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
