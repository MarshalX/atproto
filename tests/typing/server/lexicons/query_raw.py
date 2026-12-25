import typing_extensions as te
from atproto_client.models import base
from atproto_lexicon import method


class ServerParams(base.ParamsModelBase):
    limit: int = 50


class Data(base.DataModelBase):
    text: str


class Response(base.ResponseModelBase):
    uri: str


class Event(base.ModelBase):
    seq: int


Main: te.Final = method.Query[ServerParams, bytes](
    nsid='com.example.queryRaw', params=ServerParams, output_ref=bytes, output_encoding='*/*'
)
