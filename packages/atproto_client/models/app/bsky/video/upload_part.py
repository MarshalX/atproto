#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import base, models_loader, strict_lexicon


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`app.bsky.video.uploadPart`."""

    job_id: te.Annotated[
        str, Field(min_length=1, max_length=256), strict_lexicon.StringLength(max_bytes=256)
    ]  #: Job id.
    part_number: int = Field(ge=1)  #: Part number.


class ParamsDict(t.TypedDict):
    job_id: str  #: Job id.
    part_number: int  #: Part number.


#: Data raw data type.
Data: te.TypeAlias = bytes


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.video.uploadPart`."""

    part_number: int = Field(ge=1)  #: Part number.
    size_bytes: int  #: Size bytes.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.video._upload_part import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
