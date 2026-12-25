"""Encoding of models for the wire formats of the data model: DAG-CBOR and JSON."""

import typing as t
from dataclasses import dataclass
from functools import cache

import typing_extensions as te
from atproto_core.cid import CID
from pydantic import BaseModel
from pydantic.fields import FieldInfo
from pydantic_core import to_json

from atproto_client.models.base import ModelBase
from atproto_client.models.blob_ref import BlobRef, IpldLink
from atproto_client.models.bytes_type import _BYTES_KEY, _decode_json_bytes, _encode_json_bytes
from atproto_client.models.dot_dict import DotDict
from atproto_client.models.strict_lexicon import get_nullable

_LINK_KEY = '$link'
_TYPE_FIELD = 'py_type'
_PLAIN_TYPES = frozenset({str, int, bool, float, type(None)})

_Encodable = t.Union[DotDict, BaseModel, t.Dict[str, t.Any]]


def to_data_model(model: _Encodable) -> t.Dict[str, t.Any]:
    """Convert a model to the values that DAG-CBOR encodes.

    Links are :obj:`atproto_core.cid.CID` and bytes are :obj:`bytes`. A nullable field stays as an explicit
    :obj:`None` if the lexicon requires it or if it was set. Other fields that are :obj:`None` are left out.
    An object in a field that allows only its type has a ``$type`` only if it was set.

    Args:
        model: Model, or a dictionary that may have models inside.

    Raises:
        ValueError: A link or bytes inside are malformed.
    """
    data: t.Dict[str, t.Any] = _BINARY.convert(model)
    return data


def to_data_model_json(model: _Encodable) -> str:
    """Convert a model to JSON, with links as ``{"$link": ...}`` and bytes as ``{"$bytes": ...}``.

    :func:`to_data_model` describes which fields are left out.

    Args:
        model: Model, or a dictionary that may have models inside.

    Raises:
        ValueError: A link or bytes inside are malformed.
    """
    return to_json(_JSON.convert(model)).decode('UTF-8')


class _Field(t.NamedTuple):
    """What the encoding of a field depends on."""

    name: str
    property_name: str
    is_nullable: bool
    is_required: bool
    #: The ``$type`` of its objects would only repeat what the lexicon says.
    has_single_type: bool


@cache
def _get_fields(model: t.Type[BaseModel]) -> t.Tuple[_Field, ...]:
    # an instance made by `model_construct` may exist before the types of its fields are resolved
    model.model_rebuild()

    fields = []
    for name, field in model.model_fields.items():
        nullable = get_nullable(field)
        fields.append(
            _Field(
                name=name,
                property_name=field.serialization_alias or name,
                is_nullable=nullable is not None,
                is_required=nullable is not None and nullable.required,
                has_single_type=_has_single_type(field.annotation, field),
            )
        )

    return tuple(fields)


def _has_single_type(annotation: t.Any, *metadata: t.Any) -> bool:
    if any(isinstance(item, FieldInfo) and item.discriminator is not None for item in metadata):
        return False

    origin: object = te.get_origin(annotation)
    if origin is te.Annotated:
        inner, *inner_metadata = te.get_args(annotation)
        return _has_single_type(inner, *inner_metadata)
    if origin in (list, t.Union):
        members = [arg for arg in te.get_args(annotation) if arg is not type(None)]
        return len(members) == 1 and _has_single_type(members[0])

    return isinstance(annotation, type) and issubclass(annotation, ModelBase)


@dataclass(frozen=True)
class _Encoding:
    """Conversion of values that differs only in how links and bytes look."""

    encode_link: t.Callable[[CID], object]
    encode_bytes: t.Callable[[bytes], object]

    def convert(self, value: t.Any) -> t.Any:
        # most values are plain, and a response has tens of thousands of them
        if type(value) in _PLAIN_TYPES:
            return value
        if isinstance(value, BlobRef):
            ref = self.encode_link(value.cid)
            return {'$type': 'blob', 'ref': ref, 'mimeType': value.mime_type, 'size': value.size}
        if isinstance(value, IpldLink):
            return self.encode_link(CID(value.link))
        if isinstance(value, BaseModel):
            return self._convert_model(value)
        if isinstance(value, DotDict):
            return self._convert_dict(value.to_dict())
        if isinstance(value, dict):
            return self._convert_dict(t.cast('t.Dict[str, t.Any]', value))
        if isinstance(value, (list, tuple)):
            return [self.convert(item) for item in t.cast('t.Sequence[t.Any]', value)]
        if isinstance(value, CID):
            return self.encode_link(value)
        if isinstance(value, bytes):
            return self.encode_bytes(value)

        return value

    def _convert_model(self, model: BaseModel) -> t.Dict[str, t.Any]:
        data: t.Dict[str, t.Any] = {}
        for field in _get_fields(type(model)):
            value = getattr(model, field.name)
            if value is None:
                is_set = field.is_nullable and field.name in model.__pydantic_fields_set__
                if is_set or field.is_required:
                    data[field.property_name] = None
                continue

            data[field.property_name] = self._convert_untyped(value) if field.has_single_type else self.convert(value)

        for name, value in (model.model_extra or {}).items():
            data[name] = self.convert(value)

        return data

    def _convert_untyped(self, value: t.Any) -> t.Any:
        """Convert an object, or an array of them, without the types that nobody set."""
        if isinstance(value, list):
            return [self._convert_untyped(item) for item in t.cast('t.List[t.Any]', value)]

        data = self.convert(value)
        if isinstance(value, ModelBase) and _TYPE_FIELD not in value.__pydantic_fields_set__:
            data.pop('$type', None)

        return data

    def _convert_dict(self, value: t.Dict[str, t.Any]) -> t.Any:
        if len(value) == 1:
            if _LINK_KEY in value:
                return self.encode_link(CID(value[_LINK_KEY]))
            if _BYTES_KEY in value:
                raw = _decode_json_bytes(value)
                return self.encode_bytes(raw) if isinstance(raw, bytes) else raw

        return {key: self.convert(item) for key, item in value.items()}


def _encode_json_link(link: CID) -> t.Dict[str, str]:
    return {_LINK_KEY: str(link)}


_BINARY: t.Final = _Encoding(encode_link=lambda link: link, encode_bytes=lambda value: value)
_JSON: t.Final = _Encoding(encode_link=_encode_json_link, encode_bytes=_encode_json_bytes)
