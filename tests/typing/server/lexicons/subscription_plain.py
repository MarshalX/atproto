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


Main: te.Final = method.Subscription[None, Event](nsid='com.example.subscriptionPlain', message_refs={'#event': Event})
