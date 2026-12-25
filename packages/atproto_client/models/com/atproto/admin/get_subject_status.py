#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base, unknown_union


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.admin.getSubjectStatus`."""

    blob: t.Optional[string_formats.Cid] = None  #: Blob.
    did: t.Optional[string_formats.Did] = None  #: Did.
    uri: t.Optional[string_formats.AtUri] = None  #: Uri.


class ParamsDict(t.TypedDict):
    blob: te.NotRequired[t.Optional[string_formats.Cid]]  #: Blob.
    did: te.NotRequired[t.Optional[string_formats.Did]]  #: Did.
    uri: te.NotRequired[t.Optional[string_formats.AtUri]]  #: Uri.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.admin.getSubjectStatus`."""

    subject: unknown_union.OpenUnion[
        t.Union[
            'models.ComAtprotoAdminDefs.RepoRef',
            'models.ComAtprotoRepoStrongRef.Main',
            'models.ComAtprotoAdminDefs.RepoBlobRef',
        ]
    ]  #: Subject.
    deactivated: t.Optional['models.ComAtprotoAdminDefs.StatusAttr'] = None  #: Deactivated.
    takedown: t.Optional['models.ComAtprotoAdminDefs.StatusAttr'] = None  #: Takedown.


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.admin._get_subject_status import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
