import typing as t

import libipld
import typing_extensions as te
from pydantic import GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import PydanticCustomError, core_schema

from atproto_core._strict_lexicon import is_strict_lexicon

CID = libipld.CID
Multihash = libipld.Multihash

_LINK_KEY = '$link'


def _parse_link(value: t.Dict[str, str]) -> CID:
    if _LINK_KEY not in value:
        raise PydanticCustomError('cid_link', "Link should have only the '$link' field")

    return CID(value[_LINK_KEY])


def _parse_bare(value: t.Union[str, bytes], info: core_schema.ValidationInfo) -> CID:
    if is_strict_lexicon(info):
        raise PydanticCustomError('cid_not_link', "Input should be an object with the '$link' field")

    return CID(value)


class _CIDPydanticAnnotation:
    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        _source_type: t.Any,
        _handler: t.Callable[[t.Any], core_schema.CoreSchema],
    ) -> core_schema.CoreSchema:
        """Accept a `CID`, a JSON link, or a bare string or bytes; serialize to the string form.

        Strict lexicon validation refuses the bare forms.
        """
        from_str_schema = core_schema.chain_schema(
            [
                core_schema.str_schema(),
                core_schema.with_info_plain_validator_function(_parse_bare),
            ]
        )

        from_bytes_schema = core_schema.chain_schema(
            [
                core_schema.bytes_schema(),
                core_schema.with_info_plain_validator_function(_parse_bare),
            ]
        )

        from_link_schema = core_schema.chain_schema(
            [
                core_schema.dict_schema(
                    core_schema.str_schema(), core_schema.str_schema(), min_length=1, max_length=1, strict=True
                ),
                core_schema.no_info_plain_validator_function(_parse_link),
            ]
        )

        return core_schema.json_or_python_schema(
            json_schema=core_schema.union_schema([from_str_schema, from_link_schema]),
            python_schema=core_schema.union_schema(
                [
                    core_schema.is_instance_schema(CID),
                    from_str_schema,
                    from_bytes_schema,
                    from_link_schema,
                ]
            ),
            serialization=core_schema.plain_serializer_function_ser_schema(str),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, _core_schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return handler(core_schema.str_schema())


CIDType = te.Annotated[CID, _CIDPydanticAnnotation]
