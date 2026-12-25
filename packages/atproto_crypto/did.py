import typing as t
from dataclasses import dataclass

from atproto_crypto.consts import (
    BASE58_MULTIBASE_PREFIX,
    DID_KEY_PREFIX,
    P256_DID_PREFIX,
    P256_JWT_ALG,
    SECP256K1_DID_PREFIX,
    SECP256K1_JWT_ALG,
)
from atproto_crypto.exceptions import (
    IncorrectDidKeyPrefixError,
    IncorrectMultikeyPrefixError,
    MalformedPublicKeyError,
    UnsupportedKeyTypeError,
)
from atproto_crypto.multibase import bytes_to_multibase, multibase_to_bytes

if t.TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

    from atproto_crypto.algs.base_alg import AlgBase

_MAX_MULTIBASE_KEY_LEN: t.Final = 1024


@dataclass
class Multikey:
    jwt_alg: str
    key_bytes: bytes

    @staticmethod
    def from_str(multikey: str) -> 'Multikey':
        """Create multikey from string.

        Args:
            multikey: Multikey.

        Returns:
            :obj:`Multikey`: Multikey.
        """
        return parse_multikey(multikey)

    def to_str(self) -> str:
        """Format multikey.

        Returns:
            str: Multikey.
        """
        return format_multikey(self.jwt_alg, self.key_bytes)


def _get_algorithm(jwt_alg: str) -> 'AlgBase':
    # imported on use: `cryptography` is slow to import, and parsing DID documents does not need it
    from atproto_crypto.algs import ALGORITHM_TO_CLASS

    return ALGORITHM_TO_CLASS[jwt_alg]()


def get_multikey_alg(multikey: str) -> str:
    """Get JWT alg for multikey.

    Args:
        multikey: Multikey.

    Returns:
        str: JWT alg.
    """
    if not multikey.startswith(BASE58_MULTIBASE_PREFIX):
        raise IncorrectMultikeyPrefixError(f'Incorrect prefix for multikey {multikey}')

    prefixed_bytes = multibase_to_bytes(multikey)
    if prefixed_bytes.startswith(P256_DID_PREFIX):
        return P256_JWT_ALG
    if prefixed_bytes.startswith(SECP256K1_DID_PREFIX):
        return SECP256K1_JWT_ALG

    raise UnsupportedKeyTypeError('Unsupported key type')


def parse_multikey(multikey: str) -> Multikey:
    """Parse multikey.

    Args:
        multikey: Multikey.

    Returns:
        :obj:`Multikey`: Multikey.

    Raises:
        :obj:`IncorrectMultikeyPrefixError`: Incorrect prefix for multikey.
        :obj:`UnsupportedKeyTypeError`: Unsupported key type.
    """
    if not multikey.startswith(BASE58_MULTIBASE_PREFIX):
        raise IncorrectMultikeyPrefixError(f'Incorrect prefix for multikey {multikey}')

    prefixed_bytes = multibase_to_bytes(multikey)
    if prefixed_bytes.startswith(P256_DID_PREFIX):
        jwt_alg = P256_JWT_ALG
        compressed_key_bytes = prefixed_bytes[len(P256_DID_PREFIX) :]
        key_bytes = _get_algorithm(jwt_alg).decompress_pubkey(compressed_key_bytes)
    elif prefixed_bytes.startswith(SECP256K1_DID_PREFIX):
        jwt_alg = SECP256K1_JWT_ALG
        compressed_key_bytes = prefixed_bytes[len(SECP256K1_DID_PREFIX) :]
        key_bytes = _get_algorithm(jwt_alg).decompress_pubkey(compressed_key_bytes)
    else:
        raise UnsupportedKeyTypeError('Unsupported key type')

    return Multikey(jwt_alg, key_bytes)


def format_multikey(jwt_alg: str, key: bytes) -> str:
    """Format multikey to multibase.

    Compress pubkey and encode with base58btc.

    Args:
        jwt_alg: JWT alg.
        key: Key bytes.

    Returns:
        str: Multikey in multibase.

    Raises:
        :obj:`UnsupportedKeyTypeError`: Unsupported key type.
    """
    if jwt_alg == P256_JWT_ALG:
        prefix = P256_DID_PREFIX
        compressed_key_bytes = _get_algorithm(jwt_alg).compress_pubkey(key)
    elif jwt_alg == SECP256K1_JWT_ALG:
        prefix = SECP256K1_DID_PREFIX
        compressed_key_bytes = _get_algorithm(jwt_alg).compress_pubkey(key)
    else:
        raise UnsupportedKeyTypeError('Unsupported key type')

    prefixed_bytes = prefix + compressed_key_bytes
    return bytes_to_multibase(BASE58_MULTIBASE_PREFIX, prefixed_bytes)


def parse_did_key(did_key: str) -> Multikey:
    """Parse DID key.

    Args:
        did_key: DID key.

    Returns:
        :obj:`Multikey`: Multikey.

    Raises:
        :obj:`IncorrectDidKeyPrefixError`: Incorrect prefix for DID key.
    """
    if not did_key.startswith(DID_KEY_PREFIX):
        raise IncorrectDidKeyPrefixError(f'Incorrect prefix for DID key {did_key}')

    return parse_multikey(did_key[len(DID_KEY_PREFIX) :])


def format_did_key(jwt_alg: str, key: bytes) -> str:
    """Format DID key.

    Args:
        jwt_alg: JWT alg.
        key: Key bytes.

    Returns:
        str: DID key.
    """
    return f'{DID_KEY_PREFIX}{format_multikey(jwt_alg, key)}'


def format_did_key_multikey(multikey: str) -> str:
    """Format DID key from multikey.

    Args:
        multikey: Multikey.

    Returns:
        :obj:`str`: DID key.
    """
    return f'{DID_KEY_PREFIX}{multikey}'


def _format_did_key_multibase(jwt_alg: str, key: str) -> str:
    try:
        return format_did_key(jwt_alg, multibase_to_bytes(key))
    except ValueError as e:
        raise MalformedPublicKeyError('Malformed public key') from e


def get_did_key(key_type: str, key: str) -> t.Optional[str]:
    """Get DID key.

    Note:
        A key of the ``Multikey`` type is not decoded, so only its length is checked.

    Args:
        key_type: Key type.
        key: Key.

    Returns:
        :obj:`str`: DID key or ``None`` if a key type is not supported.

    Raises:
        :obj:`MalformedPublicKeyError`: The key is too long or is not a public key of the given type.
    """
    # decoding base58 takes quadratic time
    if len(key) > _MAX_MULTIBASE_KEY_LEN:
        raise MalformedPublicKeyError('Public key is too long')

    if key_type == 'EcdsaSecp256r1VerificationKey2019':
        return _format_did_key_multibase(P256_JWT_ALG, key)
    if key_type == 'EcdsaSecp256k1VerificationKey2019':
        return _format_did_key_multibase(SECP256K1_JWT_ALG, key)
    if key_type == 'Multikey':
        # Multikey is compressed already
        return format_did_key_multikey(key)

    return None


def private_key_to_did_key(private_key: 'EllipticCurvePrivateKey') -> str:
    """Get DID key of the public key of a private key.

    Args:
        private_key: P-256 or secp256k1 private key.

    Returns:
        :obj:`str`: DID key.

    Raises:
        :obj:`UnsupportedKeyTypeError`: Unsupported key type.
    """
    # imported on use: `cryptography` is slow to import, and parsing DID documents does not need it
    from cryptography.hazmat.primitives import serialization

    from atproto_crypto.algs import get_private_key_algorithm

    algorithm = get_private_key_algorithm(private_key)
    key_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.X962, format=serialization.PublicFormat.UncompressedPoint
    )

    return format_did_key(algorithm.NAME, key_bytes)
