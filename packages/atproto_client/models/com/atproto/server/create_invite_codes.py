#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import models_loader, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Data(base.DataModelBase):
    """Input data model for :obj:`com.atproto.server.createInviteCodes`."""

    code_count: int = 1  #: Code count.
    use_count: int  #: Use count.
    for_accounts: t.Optional[t.List[string_formats.Did]] = None  #: For accounts.


class DataDict(t.TypedDict):
    code_count: int  #: Code count.
    use_count: int  #: Use count.
    for_accounts: te.NotRequired[t.Optional[t.List[string_formats.Did]]]  #: For accounts.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`com.atproto.server.createInviteCodes`."""

    codes: t.List['models.ComAtprotoServerCreateInviteCodes.AccountCodes']  #: Codes.


class AccountCodes(base.ModelBase):
    """Definition model for :obj:`com.atproto.server.createInviteCodes`."""

    account: str  #: Account.
    codes: t.List[str]  #: Codes.

    py_type: t.Literal['com.atproto.server.createInviteCodes#accountCodes'] = Field(
        default='com.atproto.server.createInviteCodes#accountCodes', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.server._create_invite_codes import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
