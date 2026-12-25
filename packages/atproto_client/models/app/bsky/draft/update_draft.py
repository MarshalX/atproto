#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`app.bsky.draft.updateDraft`."""

    draft: 'models.AppBskyDraftDefs.DraftWithId'  #: Draft.


class DataDict(t.TypedDict):
    draft: 'models.AppBskyDraftDefs.DraftWithId'  #: Draft.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.draft._update_draft import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
