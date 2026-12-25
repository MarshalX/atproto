#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, models_loader


class Data(base.DataModelBase):
    """Input data model for :obj:`app.bsky.contact.verifyPhone`."""

    code: str  #: The code received via SMS as a result of the call to `app.bsky.contact.startPhoneVerification`.
    phone: str  #: The phone number to verify. Should be the same as the one passed to `app.bsky.contact.startPhoneVerification`.


class DataDict(t.TypedDict):
    code: str  #: The code received via SMS as a result of the call to `app.bsky.contact.startPhoneVerification`.
    phone: str  #: The phone number to verify. Should be the same as the one passed to `app.bsky.contact.startPhoneVerification`.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`app.bsky.contact.verifyPhone`."""

    token: str  #: JWT to be used in a call to `app.bsky.contact.importContacts`. It is only valid for a single call.


if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.contact._verify_phone import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
