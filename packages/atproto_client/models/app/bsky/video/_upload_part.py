#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.app.bsky.video.upload_part import Data, Params, Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = Params


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal[
    'UploadNotFound',
    'UploadExpired',
    'InvalidPartNumber',
    'PartSizeMismatch',
    'UploadNotReady',
    'UploadFailed',
    'UploadAborted',
    'UploadAlreadyCompleted',
    'ServiceOverloaded',
]


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='app.bsky.video.uploadPart',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/octet-stream',
    output_ref=Response,
    output_encoding='application/json',
    errors=(
        'UploadNotFound',
        'UploadExpired',
        'InvalidPartNumber',
        'PartSizeMismatch',
        'UploadNotReady',
        'UploadFailed',
        'UploadAborted',
        'UploadAlreadyCompleted',
        'ServiceOverloaded',
    ),
)
