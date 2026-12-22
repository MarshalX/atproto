#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import base, string_formats


class Data(base.DataModelBase):
    """Input data model for :obj:`internal.bsky.contact.sendNotification`."""

    from_: string_formats.Did  #: From.
    to: string_formats.Did  #: To.


class DataDict(t.TypedDict):
    from_: string_formats.Did  #: From.
    to: string_formats.Did  #: To.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`internal.bsky.contact.sendNotification`."""
