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


class Params(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.signature.findRelatedAccounts`."""

    did: string_formats.Did  #: Did.
    cursor: t.Optional[str] = None  #: Cursor.
    limit: te.Annotated[t.Optional[int], Field(ge=1, le=100)] = None  #: Limit.


class ParamsDict(t.TypedDict):
    did: string_formats.Did  #: Did.
    cursor: te.NotRequired[t.Optional[str]]  #: Cursor.
    limit: te.NotRequired[t.Optional[int]]  #: Limit.


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.signature.findRelatedAccounts`."""

    accounts: t.List['models.ToolsOzoneSignatureFindRelatedAccounts.RelatedAccount']  #: Accounts.
    cursor: t.Optional[str] = None  #: Cursor.

    def get_page_items(self) -> t.List['models.ToolsOzoneSignatureFindRelatedAccounts.RelatedAccount']:
        """Get the items of this page."""
        return self.accounts


class RelatedAccount(base.ModelBase):
    """Definition model for :obj:`tools.ozone.signature.findRelatedAccounts`."""

    account: 'models.ComAtprotoAdminDefs.AccountView'  #: Account.
    similarities: t.Optional[t.List['models.ToolsOzoneSignatureDefs.SigDetail']] = None  #: Similarities.

    py_type: t.Literal['tools.ozone.signature.findRelatedAccounts#relatedAccount'] = Field(
        default='tools.ozone.signature.findRelatedAccounts#relatedAccount', alias='$type', frozen=True
    )


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.signature._find_related_accounts import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
