import json

import pytest
from atproto_crypto.consts import P256_CURVE_ORDER, SECP256K1_CURVE_ORDER
from atproto_crypto.did import private_key_to_did_key
from atproto_crypto.exceptions import UnsupportedKeyTypeError
from atproto_crypto.jwk import base64url_decode
from atproto_crypto.jws import sign_jwt
from atproto_crypto.verify import verify_signature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

_CURVE_IDS = ['p256', 'secp256k1']


@pytest.mark.parametrize(
    ('curve', 'curve_order'),
    [(ec.SECP256R1(), P256_CURVE_ORDER), (ec.SECP256K1(), SECP256K1_CURVE_ORDER)],
    ids=_CURVE_IDS,
)
def test_sign_jwt_returns_low_s_signatures_accepted_by_verifier(curve: ec.EllipticCurve, curve_order: int) -> None:
    private_key = ec.generate_private_key(curve)
    did_key = private_key_to_did_key(private_key)

    for i in range(64):
        signing_input, encoded_signature = sign_jwt({'typ': 'JWT'}, {'jti': str(i)}, private_key).rsplit('.', 1)
        signature = base64url_decode(encoded_signature)

        assert len(signature) == 64
        assert int.from_bytes(signature[32:], 'big') <= curve_order // 2
        assert verify_signature(did_key, signing_input.encode(), signature)
        assert not verify_signature(did_key, f'{signing_input}x'.encode(), signature)


@pytest.mark.parametrize(('curve', 'alg'), [(ec.SECP256R1(), 'ES256'), (ec.SECP256K1(), 'ES256K')], ids=_CURVE_IDS)
def test_sign_jwt_is_a_valid_compact_jws(curve: ec.EllipticCurve, alg: str) -> None:
    private_key = ec.generate_private_key(curve)

    jwt = sign_jwt({'typ': 'dpop+jwt', 'alg': 'none'}, {'jti': 'abc', 'iat': 1}, private_key)
    header, payload, signature = jwt.split('.')

    assert '=' not in jwt
    assert json.loads(base64url_decode(header)) == {'typ': 'dpop+jwt', 'alg': alg}
    assert json.loads(base64url_decode(payload)) == {'jti': 'abc', 'iat': 1}

    raw = base64url_decode(signature)
    der = encode_dss_signature(int.from_bytes(raw[:32], 'big'), int.from_bytes(raw[32:], 'big'))
    # raises on an invalid signature
    private_key.public_key().verify(der, f'{header}.{payload}'.encode(), ec.ECDSA(hashes.SHA256()))


def test_sign_jwt_rejects_unsupported_curve() -> None:
    with pytest.raises(UnsupportedKeyTypeError):
        sign_jwt({}, {}, ec.generate_private_key(ec.SECP384R1()))
