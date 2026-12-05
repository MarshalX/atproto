"""Builds CAR files in memory so tests never need captured network data."""

import hashlib
import os
import typing as t

import libipld
from atproto_core.car._mst import key_layer

_CID_V1 = b'\x01'
_DAG_CBOR = b'\x71'
_SHA2_256 = b'\x12\x20'  # multihash code 0x12, digest length 0x20


def make_cid(block: bytes) -> bytes:
    """Binary CIDv1 of a DAG-CBOR block: its sha2-256 digest."""
    return _CID_V1 + _DAG_CBOR + _SHA2_256 + hashlib.sha256(block).digest()


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        out.append(byte | 0x80 if value else byte)
        if not value:
            return bytes(out)


def _cbor_cid_link(cid: bytes) -> bytes:
    """DAG-CBOR tag 42 around the CID, identity-multibase prefixed."""
    body = b'\x00' + cid
    return b'\xd8\x2a\x58' + bytes([len(body)]) + body


def _header(root: bytes) -> bytes:
    """DAG-CBOR ``{'roots': [root], 'version': 1}``, keys in canonical order."""
    return b'\xa2\x65roots\x81' + _cbor_cid_link(root) + b'\x67version\x01'


def encode_car(blocks: t.Sequence[t.Mapping[str, object]]) -> bytes:
    """Encode blocks as a CARv1 file rooted at the first one."""
    encoded = [libipld.encode_dag_cbor(block) for block in blocks]
    cids = [make_cid(block) for block in encoded]

    parts = [_header(cids[0])]
    parts = [_varint(len(parts[0])), *parts]
    for cid, block in zip(cids, encoded):
        parts.append(_varint(len(cid) + len(block)))
        parts.append(cid)
        parts.append(block)

    return b''.join(parts)


def common_prefix_len(a: bytes, b: bytes) -> int:
    return len(os.path.commonprefix([a, b]))


def build_mst(entries: t.Mapping[str, libipld.CID], blocks: t.Dict[libipld.CID, t.Any]) -> libipld.CID:
    """Build the MST of ``entries`` into ``blocks`` and return its root."""
    items = sorted(entries.items())
    layer = max((key_layer(key.encode()) for key, _ in items), default=0)
    return _build_node(items, layer, blocks)


def _build_node(
    items: t.List[t.Tuple[str, libipld.CID]], layer: int, blocks: t.Dict[libipld.CID, t.Any]
) -> libipld.CID:
    keys = [(key, value) for key, value in items if key_layer(key.encode()) == layer]
    gaps: t.List[t.List[t.Tuple[str, libipld.CID]]] = [[]]
    for key, value in items:
        if key_layer(key.encode()) == layer:
            gaps.append([])
        else:
            gaps[-1].append((key, value))
    subtrees = [_build_node(gap, layer - 1, blocks) if gap else None for gap in gaps]

    entries: t.List[t.Dict[str, t.Any]] = []
    last_key = b''
    for (key, value), subtree in zip(keys, subtrees[1:]):
        key_bytes = key.encode()
        prefix = common_prefix_len(key_bytes, last_key)
        entries.append({'p': prefix, 'k': key_bytes[prefix:], 'v': value, 't': subtree})
        last_key = key_bytes

    node = {'l': subtrees[0], 'e': entries}
    cid = libipld.CID(make_cid(libipld.encode_dag_cbor(node)))
    blocks[cid] = node
    return cid
