#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.temp.dereferenceScope`."""

    scope: str  #: The scope reference (starts with 'ref:').


class ParamsDict(t.TypedDict):
    scope: str  #: The scope reference (starts with 'ref:').


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.temp.dereferenceScope`."""

    scope: str  #: The full oauth permission scope.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.temp._dereference_scope import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
