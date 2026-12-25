#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import models_loader, strict_lexicon

if t.TYPE_CHECKING:
    from atproto_client.models.blob_ref import BlobRef
from atproto_client.models import base

#: Data raw data type.
Data: te.TypeAlias = bytes


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.repo.uploadBlob`."""

    blob: te.Annotated['BlobRef', strict_lexicon.Blob()]  #: Blob.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.repo._upload_blob import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
