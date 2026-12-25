import json
import typing as t

import libipld
import pytest
from atproto_core.car import CAR
from atproto_core.cid import CID, CIDType
from pydantic import BaseModel, ValidationError

from .car_builder import encode_car, make_cid


def test_cid_decode_str() -> None:
    test_cid = 'bafyreihiurhwu7dp63wcu5x266pa7fiqm2zea7za4zfxz7hb3jhien7y5a'
    cid = CID.decode(test_cid)

    assert test_cid == str(cid)


def test_cid_decode_bytes() -> None:
    test_cid_str = 'bafyreibxym5cil3nzknuvhvtqexje2qr2weurpndoanv6lytwx3mhmh5uq'
    test_cid_bytes = (
        b'\x01q\x12 7\xc3:$/m\xca\x9bJ\x9e\xb3\x81.\x92j\x11\xd5\x89H\xbd\xa3p\x1b_/\x13\xb5\xf6\xc3\xb0\xfd\xa4'
    )
    cid = CID.decode(test_cid_bytes)

    assert bytes(cid) == test_cid_bytes
    assert cid.encode() == test_cid_str


def test_cid_equal() -> None:
    test_cid = 'bafyreihiurhwu7dp63wcu5x266pa7fiqm2zea7za4zfxz7hb3jhien7y5a'

    cid1 = CID.decode(test_cid)
    cid2 = CID.decode(test_cid)

    assert cid1 == cid2
    assert hash(cid1) == hash(cid2)

    assert cid1 != test_cid
    assert cid1 != b'blabla'


class _TestModel(BaseModel):
    cid: CIDType


def test_cid_type_str() -> None:
    test_cid = 'bafyreihiurhwu7dp63wcu5x266pa7fiqm2zea7za4zfxz7hb3jhien7y5a'

    model = _TestModel(cid=test_cid)

    assert isinstance(model.cid, CID)
    assert model.cid == CID.decode(test_cid)

    model_json = model.model_dump_json()
    assert model_json == f'{{"cid":"{test_cid}"}}'

    expected_json_schema = {
        'title': '_TestModel',
        'type': 'object',
        'properties': {
            'cid': {
                'title': 'Cid',
                'type': 'string',
            },
        },
        'required': ['cid'],
    }
    schema = model.model_json_schema()
    assert schema == expected_json_schema


def test_cid_type_bytes() -> None:
    test_cid = b'\x01q\x12 7\xc3:$/m\xca\x9bJ\x9e\xb3\x81.\x92j\x11\xd5\x89H\xbd\xa3p\x1b_/\x13\xb5\xf6\xc3\xb0\xfd\xa4'

    model = _TestModel(cid=test_cid)

    assert isinstance(model.cid, CID)
    assert model.cid == CID.decode(test_cid)

    model_json = model.model_dump_json()
    assert model_json == f'{{"cid":"{model.cid}"}}'


def test_cid_from_bytes() -> None:
    test_cid_bytes = make_cid(libipld.encode_dag_cbor({'text': 'synthetic block'}))

    cid = CID(test_cid_bytes)

    assert cid.version == 1
    assert cid.codec == 113
    assert cid.encode() == libipld.encode_cid(test_cid_bytes)
    assert cid == CID(cid.encode())
    assert hash(cid) == hash(CID(cid.encode()))


def test_car_blocks_lookup_by_cid() -> None:
    root_block = {'text': 'synthetic root block'}
    child_block = {'text': 'synthetic child block'}
    car = CAR.from_bytes(encode_car([root_block, child_block]))

    assert len(car.blocks) == 2
    assert car.root == CID(make_cid(libipld.encode_dag_cbor(root_block)))

    for block_cid in car.blocks:
        assert car.blocks[block_cid] in (root_block, child_block)
        assert car.blocks[CID(str(block_cid))] == car.blocks[block_cid]
        assert str(block_cid) not in car.blocks


def test_cid_fields_match_decode_cid() -> None:
    test_cid = 'bafyreihiurhwu7dp63wcu5x266pa7fiqm2zea7za4zfxz7hb3jhien7y5a'
    decoded = libipld.decode_cid(test_cid)

    cid = CID.decode(test_cid)
    assert cid.version == decoded['version']
    assert cid.codec == decoded['codec']
    assert cid.hash.code == decoded['hash']['code']
    assert cid.hash.size == decoded['hash']['size']
    assert cid.hash.digest == decoded['hash']['digest']


def test_cid_decode_still_validates() -> None:
    with pytest.raises(ValueError):
        CID.decode('not-a-cid')


_CID = 'bafyreihiurhwu7dp63wcu5x266pa7fiqm2zea7za4zfxz7hb3jhien7y5a'
_STRICT = {'strict_lexicon': True}


@pytest.mark.parametrize('context', [None, _STRICT])
def test_cid_type_link(context: t.Optional[t.Dict[str, bool]]) -> None:
    data = {'cid': {'$link': _CID}}

    assert _TestModel.model_validate(data, context=context).cid == CID(_CID)
    assert _TestModel.model_validate_json(json.dumps(data), context=context).cid == CID(_CID)
    assert _TestModel.model_validate({'cid': CID(_CID)}, context=context).cid == CID(_CID)


@pytest.mark.parametrize('link', [{'$link': _CID, 'a': 'b'}, {'link': _CID}, {}, {'$link': 'nope'}, {'$link': 1}])
def test_cid_type_malformed_link(link: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValidationError):
        _TestModel.model_validate({'cid': link})
    with pytest.raises(ValidationError):
        _TestModel.model_validate_json(json.dumps({'cid': link}))


@pytest.mark.parametrize('bare', [_CID, bytes(CID(_CID))])
def test_cid_type_strict_mode_refuses_bare_forms(bare: t.Union[str, bytes]) -> None:
    assert _TestModel.model_validate({'cid': bare}).cid == CID(_CID)
    with pytest.raises(ValidationError, match='cid_not_link'):
        _TestModel.model_validate({'cid': bare}, context=_STRICT)
