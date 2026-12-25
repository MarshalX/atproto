#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method

from atproto_client import models
from atproto_client.models.tools.ozone.report.get_report import Params

__all__ = ['ErrorName', 'Main', 'ServerParams']


ServerParams: te.TypeAlias = Params


ErrorName: te.TypeAlias = t.Literal['NotFound']


Main: te.Final['method.Query[ServerParams, models.ToolsOzoneReportDefs.ReportView]'] = method.Query(
    nsid='tools.ozone.report.getReport',
    params=ServerParams,
    output_ref=method.Lazy(lambda: models.ToolsOzoneReportDefs.ReportView),
    output_encoding='application/json',
    errors=('NotFound',),
)
