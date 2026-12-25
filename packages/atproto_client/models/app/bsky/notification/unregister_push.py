#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`app.bsky.notification.unregisterPush`."""

    app_id: str  #: App id.
    platform: t.Union[t.Literal['ios', 'android', 'web'], str]  #: Platform.
    service_did: string_formats.Did  #: Service did.
    token: str  #: Token.


class DataDict(t.TypedDict):
    app_id: str  #: App id.
    platform: t.Union[t.Literal['ios', 'android', 'web'], str]  #: Platform.
    service_did: string_formats.Did  #: Service did.
    token: str  #: Token.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.notification._unregister_push import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
