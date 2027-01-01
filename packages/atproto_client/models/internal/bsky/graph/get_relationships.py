#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Data(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.graph.getRelationships`."""

    actor: string_formats.AtIdentifier  #: Primary account requesting relationships for.
    others: te.Annotated[t.Optional[t.List[string_formats.AtIdentifier]], Field(max_length=200)] = (
        None  #: List of other accounts to be related back to the primary.
    )


class DataDict(t.TypedDict):
    actor: string_formats.AtIdentifier  #: Primary account requesting relationships for.
    others: te.NotRequired[
        t.Optional[t.List[string_formats.AtIdentifier]]
    ]  #: List of other accounts to be related back to the primary.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`internal.bsky.graph.getRelationships`."""

    relationships: t.List[
        unknown_union.OpenUnion[
            t.Union['models.AppBskyGraphDefs.Relationship', 'models.AppBskyGraphDefs.NotFoundActor']
        ]
    ]  #: Relationships.
    actor: t.Optional[string_formats.Did] = None  #: Actor.


if t.TYPE_CHECKING:
    from atproto_client.models.internal.bsky.graph._get_relationships import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
