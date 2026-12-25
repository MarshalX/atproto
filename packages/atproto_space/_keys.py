from atproto_crypto.exceptions import UnsupportedKeyTypeError
from cryptography.hazmat.primitives.asymmetric import ec


def ensure_p256_key(private_key: ec.EllipticCurvePrivateKey, name: str) -> None:
    """Ensure that a private key is a P-256 key.

    Args:
        private_key: Private key.
        name: What the key is for, to start the error message with.

    Raises:
        :class:`atproto_crypto.exceptions.UnsupportedKeyTypeError`: The private key is not a P-256 key.
    """
    if not isinstance(private_key.curve, ec.SECP256R1):
        raise UnsupportedKeyTypeError(f'{name} must be a P-256 key')
