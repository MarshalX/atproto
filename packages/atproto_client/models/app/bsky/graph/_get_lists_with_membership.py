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
from atproto_client.models.app.bsky.graph.get_lists_with_membership import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.graph.getListsWithMembership`."""

    actor: string_formats.AtIdentifier  #: The account (actor) to check for membership.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    purposes: t.Optional[t.List[t.Union[t.Literal['modlist', 'curatelist'], str]]] = (
        None  #: Optional filter by list purpose. If not specified, all supported types are returned.
    )


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='app.bsky.graph.getListsWithMembership',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
