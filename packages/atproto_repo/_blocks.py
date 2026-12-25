import hashlib
import typing as t

import libipld
import typing_extensions as te
from atproto_core.cid import CID

from atproto_repo.exceptions import CommitVerificationError

Blocks = t.Mapping[CID, t.Any]

MAX_BLOCK_SIZE: t.Final = 2_000_000

_CID_PREFIX: t.Final = b'\x01\x71\x12\x20'  # CIDv1, DAG-CBOR, sha2-256 of 32 bytes
_CID_SIZE: t.Final = 36
_MAX_VARINT_SIZE: t.Final = 9


def data_cid(data: bytes) -> CID:
    """Get the CID of an encoded block."""
    return CID(_CID_PREFIX + hashlib.sha256(data).digest())


def block_cid(block: t.Any) -> CID:
    """Get the CID of a value encoded as canonical DAG-CBOR."""
    return data_cid(libipld.encode_dag_cbor(block))


class CarBlocks(t.Mapping[CID, t.Any]):
    """Blocks of a CAR file, decoded on every access: decoded blocks can take 70 times the memory of the file."""

    def __init__(self, data: bytes, places: t.Dict[CID, slice]) -> None:
        self._data = data
        self._places = places

    @te.override
    def __getitem__(self, cid: CID) -> t.Any:
        return libipld.decode_dag_cbor(self._data[self._places[cid]])

    @te.override
    def __contains__(self, cid: object) -> bool:
        return cid in self._places

    @te.override
    def __iter__(self) -> t.Iterator[CID]:
        return iter(self._places)

    @te.override
    def __len__(self) -> int:
        return len(self._places)

    def get_size(self, cid: CID) -> int:
        """Get the size of an encoded block."""
        return len(self._data[self._places[cid]])


def _read_varint(data: bytes, start: int) -> t.Tuple[int, int]:
    value = 0
    for index, byte in enumerate(data[start : start + _MAX_VARINT_SIZE]):
        value |= (byte & 0x7F) << (7 * index)
        if byte < 0x80:
            return value, start + index + 1

    raise ValueError('Malformed length')


def _read_section(data: bytes, start: int) -> slice:
    size, start = _read_varint(data, start)
    if start + size > len(data):
        raise ValueError('File is cut off')

    return slice(start, start + size)


def _read_root(header: bytes) -> CID:
    content = libipld.decode_dag_cbor(header)
    if not isinstance(content, dict) or content.get('version') != 1:
        raise ValueError('Not a CAR file of version 1')

    roots = content.get('roots')
    if not isinstance(roots, list) or not roots or not isinstance(roots[0], CID):
        raise ValueError('File has no root')

    return roots[0]


def _read_block(data: bytes, section: slice) -> t.Tuple[CID, slice]:
    start = section.start + _CID_SIZE
    cid = data[section.start : start]
    if start > section.stop or not cid.startswith(_CID_PREFIX):
        raise ValueError('Block has no CID of DAG-CBOR and SHA-256')
    if section.stop - start > MAX_BLOCK_SIZE:
        raise ValueError(f'Block of {section.stop - start} bytes is over the limit of {MAX_BLOCK_SIZE}')

    block = data[start : section.stop]
    if hashlib.sha256(block).digest() != cid[len(_CID_PREFIX) :]:
        raise ValueError(f'Block does not match its CID {CID(cid)}')

    libipld.decode_dag_cbor(block, canonical=True)

    return CID(cid), slice(start, section.stop)


def _split_car(data: bytes) -> t.Tuple[CID, CarBlocks]:
    section = _read_section(data, 0)
    root = _read_root(data[section])
    places: t.Dict[CID, slice] = {}
    while section.stop < len(data):
        section = _read_section(data, section.stop)
        cid, place = _read_block(data, section)
        places[cid] = place

    return root, CarBlocks(data, places)


def read_car(data: bytes, max_size: int) -> t.Tuple[CID, CarBlocks]:
    """Read an untrusted CAR file and check every block against its CID.

    Returns:
        The first root and the blocks.

    Raises:
        :class:`atproto_repo.exceptions.CommitVerificationError`: If the file is too large or malformed, or a block is
            too large, does not match its CID or is not canonical DAG-CBOR.
    """
    if len(data) > max_size:
        raise CommitVerificationError(f'CAR file of {len(data)} bytes is over the limit of {max_size}')

    try:
        return _split_car(data)
    except (TypeError, ValueError, RecursionError) as e:
        raise CommitVerificationError(f'Invalid CAR file: {e}') from e
