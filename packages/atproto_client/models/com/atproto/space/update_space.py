#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.space.updateSpace`."""

    policy: unknown_union.OpenUnion[
        t.Union[
            'models.ComAtprotoPersonalspacePolicy.Main',
            'models.ComAtprotoMemberspacePolicy.Main',
            'models.ComAtprotoManagedspacePolicy.Main',
        ]
    ]  #: PDSes must support all of the listed policies. Other space hosts may support only some of them, and any host may support policies beyond those listed.
    space: string_formats.SpaceRef  #: Space.


class DataDict(t.TypedDict):
    policy: unknown_union.OpenUnion[
        t.Union[
            'models.ComAtprotoPersonalspacePolicy.Main',
            'models.ComAtprotoMemberspacePolicy.Main',
            'models.ComAtprotoManagedspacePolicy.Main',
        ]
    ]  #: PDSes must support all of the listed policies. Other space hosts may support only some of them, and any host may support policies beyond those listed.
    space: string_formats.SpaceRef  #: Space.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.space._update_space import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
