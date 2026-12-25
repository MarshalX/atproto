#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client.models import models_loader

if t.TYPE_CHECKING:
    from atproto_client import models
from atproto_client.models import base


class Response(base.ResponseModelBase):
    """Output data model for :obj:`tools.ozone.communication.listTemplates`."""

    communication_templates: t.List['models.ToolsOzoneCommunicationDefs.TemplateView']  #: Communication templates.


if t.TYPE_CHECKING:
    from atproto_client.models.tools.ozone.communication._list_templates import *  # noqa: F403
else:
    __getattr__ = models_loader.make_server_accessor(__name__)
