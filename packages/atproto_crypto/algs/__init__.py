import typing as t

from atproto_crypto.exceptions import UnsupportedKeyTypeError

from .p256 import P256
from .secp256k1 import Secp256k1

if t.TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

    from .base_alg import AlgBase

_ANY_ALG_TYPE = t.Union[t.Type[P256], t.Type[Secp256k1]]

AVAILABLE_ALGORITHMS: t.List[_ANY_ALG_TYPE] = [P256, Secp256k1]
ALGORITHM_TO_CLASS: t.Dict[str, _ANY_ALG_TYPE] = {alg.NAME: alg for alg in AVAILABLE_ALGORITHMS}


def get_private_key_algorithm(private_key: 'EllipticCurvePrivateKey') -> 'AlgBase':
    """Get the algorithm that signs with the given key.

    Args:
        private_key: P-256 or secp256k1 private key.

    Returns:
        :obj:`AlgBase`: Algorithm of the curve of the key.

    Raises:
        :class:`atproto_crypto.exceptions.UnsupportedKeyTypeError`: The key is on another curve.
    """
    for algorithm_class in AVAILABLE_ALGORITHMS:
        algorithm = algorithm_class()
        if algorithm.curve.name == private_key.curve.name:
            return algorithm

    raise UnsupportedKeyTypeError(f'Unsupported curve {private_key.curve.name}')


__all__ = ['ALGORITHM_TO_CLASS', 'P256', 'Secp256k1', 'get_private_key_algorithm']
