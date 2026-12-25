"""Lexicon modules that cover every shape of a method."""

import typing as t
from dataclasses import dataclass

import typing_extensions as te
from atproto_client.models import base, string_formats
from atproto_lexicon import method
from pydantic import Field

MethodT_co = t.TypeVar('MethodT_co', covariant=True)


@dataclass(frozen=True)
class LexiconModule(t.Generic[MethodT_co]):
    """Stands for a generated module."""

    Main: MethodT_co


JSON: t.Final = 'application/json'


class EchoParams(base.ParamsModelBase):
    name: str
    page_limit: te.Annotated[int, Field(ge=1, le=100)] = 50
    flag: t.Optional[bool] = None
    tags: te.Annotated[t.Optional[t.List[str]], Field(max_length=3)] = None
    numbers: t.Optional[t.List[int]] = None
    actor: t.Optional[string_formats.Did] = None
    order: t.Optional[t.Union[t.Literal['asc', 'desc'], str]] = None


class EchoResponse(base.ResponseModelBase):
    name: str
    page_limit: int
    flag: t.Optional[bool] = None
    tags: t.Optional[t.List[str]] = None
    numbers: t.Optional[t.List[int]] = None
    actor: t.Optional[str] = None


class PingResponse(base.ResponseModelBase):
    message: str
    actor: t.Optional[string_formats.Did] = None


class NoteParams(base.ParamsModelBase):
    folder: str


class NoteData(base.DataModelBase):
    text: te.Annotated[str, Field(max_length=300)]
    author: t.Optional[string_formats.Did] = None
    created_at: t.Optional[string_formats.DateTime] = None
    extra: t.Optional[t.Dict[str, t.Any]] = None


class NoteResponse(base.ResponseModelBase):
    folder: t.Optional[str] = None
    text: str


class UploadResponse(base.ResponseModelBase):
    size: int
    sha256: str
    parts: t.Optional[int] = None


class KindParams(base.ParamsModelBase):
    kind: str
    count: int = 3


class Event(base.ModelBase):
    seq: int
    text: t.Optional[str] = None

    py_type: t.Literal['com.example.subscribe#event'] = Field(
        default='com.example.subscribe#event', alias='$type', frozen=True
    )


class Notice(base.ModelBase):
    seq: int

    py_type: t.Literal['com.example.subscribeJson#notice'] = Field(
        default='com.example.subscribeJson#notice', alias='$type', frozen=True
    )


ECHO: t.Final = LexiconModule(
    method.Query[EchoParams, EchoResponse](
        'com.example.echo', params=EchoParams, output_ref=EchoResponse, output_encoding=JSON
    )
)
PING: t.Final = LexiconModule(
    method.Query[None, PingResponse]('com.example.ping', output_ref=PingResponse, output_encoding=JSON)
)
FAIL: t.Final = LexiconModule(
    method.Query[KindParams, PingResponse](
        'com.example.fail',
        params=KindParams,
        output_ref=PingResponse,
        output_encoding=JSON,
        errors=('NoteLocked',),
    )
)
WAIT: t.Final = LexiconModule(
    method.Query[None, PingResponse]('com.example.wait', output_ref=PingResponse, output_encoding=JSON)
)
DOWNLOAD: t.Final = LexiconModule(
    method.Query[KindParams, bytes]('com.example.download', params=KindParams, output_ref=bytes, output_encoding='*/*')
)
SAVE: t.Final = LexiconModule(
    method.Procedure[NoteParams, NoteData, NoteResponse](
        'com.example.save',
        params=NoteParams,
        input_ref=NoteData,
        input_encoding=JSON,
        output_ref=NoteResponse,
        output_encoding=JSON,
    )
)
CREATE: t.Final = LexiconModule(
    method.Procedure[None, NoteData, NoteResponse](
        'com.example.create',
        input_ref=NoteData,
        input_encoding=JSON,
        output_ref=NoteResponse,
        output_encoding=JSON,
    )
)
TOUCH: t.Final = LexiconModule(method.Procedure[None, None, None]('com.example.touch'))
UPLOAD: t.Final = LexiconModule(
    method.Procedure[None, bytes, UploadResponse](
        'com.example.upload',
        input_ref=bytes,
        input_encoding='*/*',
        output_ref=UploadResponse,
        output_encoding=JSON,
    )
)
UPLOAD_IMAGE: t.Final = LexiconModule(
    method.Procedure[None, bytes, UploadResponse](
        'com.example.uploadImage',
        input_ref=bytes,
        input_encoding='image/*',
        output_ref=UploadResponse,
        output_encoding=JSON,
    )
)
UPLOAD_STREAM: t.Final = LexiconModule(
    method.Procedure[None, bytes, UploadResponse](
        'com.example.uploadStream',
        input_ref=bytes,
        input_encoding='*/*',
        output_ref=UploadResponse,
        output_encoding=JSON,
    )
)
PROTECTED: t.Final = LexiconModule(
    method.Procedure[None, bytes, UploadResponse](
        'com.example.protected',
        input_ref=bytes,
        input_encoding='*/*',
        output_ref=UploadResponse,
        output_encoding=JSON,
    )
)
WHOAMI: t.Final = LexiconModule(
    method.Query[None, PingResponse]('com.example.whoami', output_ref=PingResponse, output_encoding=JSON)
)
SUBSCRIBE: t.Final = LexiconModule(
    method.Subscription[KindParams, Event](
        'com.example.subscribe', params=KindParams, message_refs={'#event': Event}, errors=('FutureCursor',)
    )
)
SUBSCRIBE_JSON: t.Final = LexiconModule(
    method.Subscription[None, Notice](
        'com.example.subscribeJson', message_refs={'#notice': Notice}, subprotocol='xrpc.v1.json'
    )
)
