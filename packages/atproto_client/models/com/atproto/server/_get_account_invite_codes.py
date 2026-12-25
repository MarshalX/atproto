#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models import base
from atproto_client.models.com.atproto.server.get_account_invite_codes import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`com.atproto.server.getAccountInviteCodes`."""

    create_available: bool = True  #: Controls whether any new 'earned' but not 'created' invites should be created.
    include_used: bool = True  #: Include used.


ErrorName: te.TypeAlias = t.Literal['DuplicateCreate']


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='com.atproto.server.getAccountInviteCodes',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
    errors=('DuplicateCreate',),
)
