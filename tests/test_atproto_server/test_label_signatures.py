import typing as t

import pytest
from atproto_client import models
from atproto_core.cbor import encode_dag
from atproto_core.did_doc import DidDocument
from atproto_crypto.algs import get_private_key_algorithm
from atproto_crypto.did import private_key_to_did_key
from atproto_crypto.verify import verify_signature
from atproto_server.label_signatures import sign_label, verify_label
from cryptography.hazmat.primitives.asymmetric.ec import SECP256K1, SECP256R1, EllipticCurve, generate_private_key

Label = models.ComAtprotoLabelDefs.Label

_CID = 'bafyreidimyfc6njtlzvuesnhzalaj7z6lfz5sysbgb6btlehycuwswp2ha'

_PRIVATE_KEY = generate_private_key(SECP256K1())
_KEY = private_key_to_did_key(_PRIVATE_KEY)
_DID = 'did:plc:labeler'
_FIELDS = {
    'ver': 1,
    'src': _DID,
    'uri': 'did:plc:subject',
    'val': 'spam',
    'cts': '2026-01-01T00:00:00.000Z',
}
_LABEL = {**_FIELDS, 'sig': get_private_key_algorithm(_PRIVATE_KEY).sign(_PRIVATE_KEY, encode_dag(_FIELDS))}


def _parse(**changes: object) -> Label:
    return Label.model_validate({**_LABEL, **changes})


def _create_document(did: str, key_id: str) -> DidDocument:
    key = {'id': key_id, 'type': 'Multikey', 'controller': did, 'publicKeyMultibase': _KEY[len('did:key:') :]}
    return DidDocument.from_dict({'id': did, 'verificationMethod': [key]})


def test_signed_label() -> None:
    assert verify_label(_parse(), _KEY)


@pytest.mark.parametrize(
    'changes',
    [
        {'val': 'wrong'},
        {'uri': 'did:plc:other'},
        {'src': 'did:plc:other'},
        {'cts': '2026-01-01T00:00:00.001Z'},
        {'neg': True},
        {'cid': _CID},
        {'exp': '2030-01-01T00:00:00.000Z'},
        {'ver': 2},
        {'ver': None},
        {'sig': None},
        {'sig': b''},
        {'sig': bytes(64)},
        {'sig': bytes(65)},
    ],
)
def test_changed_label_is_refused(changes: t.Dict[str, object]) -> None:
    assert not verify_label(_parse(**changes), _KEY)


def test_fields_without_a_value_change_nothing() -> None:
    assert verify_label(_parse(neg=False, unknown='field'), _KEY)


@pytest.mark.parametrize('curve', [SECP256K1(), SECP256R1()])
def test_sign_label(curve: EllipticCurve) -> None:
    private_key = generate_private_key(curve)
    did_key = private_key_to_did_key(private_key)
    unsigned = Label(cts='2026-01-01T00:00:00.000Z', src='did:plc:a', uri='at://did:plc:b', val='spam', cid=_CID)

    label = sign_label(unsigned, private_key)
    assert unsigned.sig is None
    assert label.ver == 1
    assert verify_label(label, did_key)
    assert not verify_label(label, _KEY)


def test_signed_bytes() -> None:
    private_key = generate_private_key(SECP256K1())
    fields = {
        'ver': 1,
        'src': 'did:plc:a',
        'uri': 'at://did:plc:b',
        'cid': _CID,
        'val': 'spam',
        'neg': True,
        'cts': '2026-01-01T00:00:00.000Z',
        'exp': '2027-01-01T00:00:00.000Z',
    }
    label = sign_label(Label.model_validate(fields), private_key)

    assert label.sig is not None
    assert verify_signature(private_key_to_did_key(private_key), encode_dag(fields), label.sig)


def test_key_from_a_did_document() -> None:
    assert verify_label(_parse(), _create_document(_DID, f'{_DID}#atproto_label'))
    assert verify_label(_parse(), _create_document(_DID, '#atproto_label'))
    assert not verify_label(_parse(), _create_document(_DID, f'{_DID}#atproto'))
    assert not verify_label(_parse(), _create_document('did:plc:other', '#atproto_label'))
