import base64
import typing as t

from atproto_core.cid import CID


def decode_json_value(value: t.Any) -> t.Any:
    """Convert links and bytes from their JSON form to the one that DAG-CBOR decodes to.

    A malformed one stays as it is, so that validation finds it.
    """
    if isinstance(value, list):
        return [decode_json_value(item) for item in t.cast('t.List[t.Any]', value)]
    if isinstance(value, dict):
        return _decode_map(t.cast('t.Dict[str, t.Any]', value))

    return value


def _decode_map(value: t.Dict[str, t.Any]) -> t.Any:
    try:
        if value.keys() == {'$link'}:
            return CID(value['$link'])
        if value.keys() == {'$bytes'}:
            return _decode_base64(value['$bytes'])
    except (TypeError, ValueError):
        return value

    return {key: decode_json_value(item) for key, item in value.items()}


def _decode_base64(text: str) -> bytes:
    padding = '=' * (-len(text) % 4)
    return base64.b64decode(text + padding, validate=True)
