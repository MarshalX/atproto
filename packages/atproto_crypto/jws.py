import json
import typing as t

from cryptography.hazmat.primitives.asymmetric import ec

from atproto_crypto.algs import get_private_key_algorithm
from atproto_crypto.jwk import base64url_encode


def _encode_segment(segment: t.Mapping[str, t.Any]) -> str:
    return base64url_encode(json.dumps(segment, separators=(',', ':')).encode('utf-8'))


def sign_jwt(
    header: t.Mapping[str, t.Any], payload: t.Mapping[str, t.Any], private_key: ec.EllipticCurvePrivateKey
) -> str:
    """Sign a JWT with ES256 or ES256K, according to the curve of the key.

    Args:
        header: JOSE header. ``alg`` is set to ``ES256`` or ``ES256K``.
        payload: Claims.
        private_key: P-256 or secp256k1 private key.

    Returns:
        :obj:`str`: JWT in the compact serialization.

    Raises:
        :class:`atproto_crypto.exceptions.UnsupportedKeyTypeError`: The private key is on another curve.
    """
    algorithm = get_private_key_algorithm(private_key)

    signing_input = f'{_encode_segment({**header, "alg": algorithm.NAME})}.{_encode_segment(payload)}'
    signature = algorithm.sign(private_key, signing_input.encode('ascii'))

    return f'{signing_input}.{base64url_encode(signature)}'
