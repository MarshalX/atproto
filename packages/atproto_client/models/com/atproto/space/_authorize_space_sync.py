#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.com.atproto.space.authorize_space_sync import Data, Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal[
    'SpaceNotFound',
    'SpaceDeleted',
    'AccountNotAuthorized',
    'AppNotAuthorized',
    'NotAuthorized',
    'InvalidDelegationToken',
    'InvalidClientAttestation',
    'RegistrationNotConfirmed',
    'RepoTakendown',
    'RepoDeactivated',
]


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='com.atproto.space.authorizeSpaceSync',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=(
        'SpaceNotFound',
        'SpaceDeleted',
        'AccountNotAuthorized',
        'AppNotAuthorized',
        'NotAuthorized',
        'InvalidDelegationToken',
        'InvalidClientAttestation',
        'RegistrationNotConfirmed',
        'RepoTakendown',
        'RepoDeactivated',
    ),
)
