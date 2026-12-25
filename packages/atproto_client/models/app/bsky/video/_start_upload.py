#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client.models.app.bsky.video.start_upload import Data, Response

__all__ = ['ErrorName', 'Main', 'ServerData', 'ServerParams']


ServerParams: te.TypeAlias = None


ServerData: te.TypeAlias = Data


ErrorName: te.TypeAlias = t.Literal[
    'UnsupportedContentType',
    'VideoTooLarge',
    'VideoTooLong',
    'BadAspectRatio',
    'DailyLimitExceeded',
    'TooManyOpenUploads',
    'UploadForbidden',
    'ServiceOverloaded',
]


Main: te.Final['method.Procedure[ServerParams, ServerData, Response]'] = method.Procedure(
    nsid='app.bsky.video.startUpload',
    params=ServerParams,
    input_ref=ServerData,
    input_encoding='application/json',
    output_ref=Response,
    output_encoding='application/json',
    errors=(
        'UnsupportedContentType',
        'VideoTooLarge',
        'VideoTooLong',
        'BadAspectRatio',
        'DailyLimitExceeded',
        'TooManyOpenUploads',
        'UploadForbidden',
        'ServiceOverloaded',
    ),
)
