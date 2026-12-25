#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models
from atproto_client.models.com.atproto.admin.get_account_info import Params

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, models.ComAtprotoAdminDefs.AccountView]'] = method.Query(
    nsid='com.atproto.admin.getAccountInfo',
    params=ServerParams,
    output_ref=method.Lazy(lambda: models.ComAtprotoAdminDefs.AccountView),
    output_encoding='application/json',
)
