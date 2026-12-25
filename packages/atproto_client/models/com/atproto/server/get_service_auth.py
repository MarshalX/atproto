#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import base, models_loader, strict_lexicon, string_formats


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.server.getServiceAuth`."""

    aud: te.Annotated[
        str, Field(max_length=2048), strict_lexicon.StringLength(max_bytes=2048)
    ]  #: The DID or `did#serviceId` reference of the service that the token will be used to authenticate with.
    exp: t.Optional[int] = (
        None  #: The time in Unix Epoch seconds that the JWT expires. Defaults to 60 seconds in the future. The service may enforce certain time bounds on tokens depending on the requested scope.
    )
    lxm: t.Optional[string_formats.Nsid] = None  #: Lexicon (XRPC) method to bind the requested token to.


class ParamsDict(t.TypedDict):
    aud: str  #: The DID or `did#serviceId` reference of the service that the token will be used to authenticate with.
    exp: te.NotRequired[
        t.Optional[int]
    ]  #: The time in Unix Epoch seconds that the JWT expires. Defaults to 60 seconds in the future. The service may enforce certain time bounds on tokens depending on the requested scope.
    lxm: te.NotRequired[t.Optional[string_formats.Nsid]]  #: Lexicon (XRPC) method to bind the requested token to.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.server.getServiceAuth`."""

    token: str  #: Token.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.server._get_service_auth import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
