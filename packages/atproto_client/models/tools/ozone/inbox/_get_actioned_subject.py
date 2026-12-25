#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client import models
from atproto_client.models import base, string_formats

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.inbox.getActionedSubject`."""

    subject: string_formats.Uri  #: DID or AT-URI of the subject to retrieve.
    cursor: t.Optional[str] = None  #: Opaque cursor for the next page of this subject's action history.
    did: t.Optional[string_formats.Did] = (
        None  #: Account to preview. Defaults to the authenticated account; another account requires an active moderator, triage, or admin credential.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Maximum number of actions to return.


ErrorName: te.TypeAlias = t.Literal['NotFound']


Main: te.Final['method.Query[ServerParams, models.ToolsOzoneInboxDefs.SubjectViewDetail]'] = method.Query(
    nsid='tools.ozone.inbox.getActionedSubject',
    params=ServerParams,
    output_ref=method.Lazy(lambda: models.ToolsOzoneInboxDefs.SubjectViewDetail),
    output_encoding='application/json',
    errors=('NotFound',),
)
