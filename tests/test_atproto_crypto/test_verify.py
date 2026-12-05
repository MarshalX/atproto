import base64
import os
import typing as t

import pytest
import typing_extensions as te
from atproto_crypto.verify import verify_signature
from pydantic import TypeAdapter

# Ref: https://github.com/bluesky-social/atproto/blob/main/interop-test-files/crypto/signature-fixtures.json
_FIXTURES_FILE_PATH = os.path.join(os.path.dirname(__file__), 'signature-fixtures.json')


class _SignatureFixture(te.TypedDict):
    comment: str
    publicKeyDid: str
    messageBase64: str
    signatureBase64: str
    validSignature: bool


def _load_test_cases() -> t.List[_SignatureFixture]:
    with open(_FIXTURES_FILE_PATH, encoding='UTF-8') as file:
        return TypeAdapter(t.List[_SignatureFixture]).validate_json(file.read())


def _fix_base64_padding(data: str) -> str:
    return data + '=='


def _decode_b64(data: str) -> bytes:
    return base64.b64decode(_fix_base64_padding(data))


@pytest.mark.parametrize('test_case', _load_test_cases(), ids=lambda x: x['comment'])
def test_verify_signature(test_case: _SignatureFixture) -> None:
    did_key = test_case['publicKeyDid']
    data = _decode_b64(test_case['messageBase64'])
    signature = _decode_b64(test_case['signatureBase64'])
    expected_valid = test_case['validSignature']

    assert verify_signature(did_key, data, signature) == expected_valid


@pytest.mark.parametrize('padding', [b'\x00', b'\x00\x00'])
def test_verify_signature_rejects_padded_signature(padding: bytes) -> None:
    test_case = next(case for case in _load_test_cases() if case['validSignature'])
    data = _decode_b64(test_case['messageBase64'])
    signature = _decode_b64(test_case['signatureBase64'])

    assert verify_signature(test_case['publicKeyDid'], data, signature)
    assert not verify_signature(test_case['publicKeyDid'], data, signature[:32] + padding + signature[32:])
