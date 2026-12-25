#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import base, models_loader, strict_lexicon, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.space.confirmRegistration`."""

    challenge: te.Annotated[str, Field(max_length=512), strict_lexicon.StringLength(max_bytes=512)]  #: Challenge.
    space: string_formats.SpaceRef  #: Space.
    token: te.Annotated[str, Field(max_length=512), strict_lexicon.StringLength(max_bytes=512)]  #: Token.


class DataDict(t.TypedDict):
    challenge: str  #: Challenge.
    space: string_formats.SpaceRef  #: Space.
    token: str  #: Token.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.space.confirmRegistration`."""

    challenge: te.Annotated[str, Field(max_length=512), strict_lexicon.StringLength(max_bytes=512)]  #: Challenge.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.space._confirm_registration import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
