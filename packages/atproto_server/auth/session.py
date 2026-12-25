"""Calls to other services on behalf of this one."""

import re
import secrets
import time
import typing as t

import httpx
import typing_extensions as te
from atproto_core.nsid import validate_nsid
from atproto_core.uri.space import is_did
from atproto_crypto.jws import sign_jwt

if t.TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

_DEFAULT_LIFETIME: t.Final = 60
_JTI_SIZE: t.Final = 16

_XRPC_PATH_REGEX: t.Final = re.compile(r'.*/xrpc/(?P<nsid>[^/]+)/?')


def create_service_jwt(
    *,
    iss: str,
    aud: str,
    lxm: str,
    private_key: 'EllipticCurvePrivateKey',
    lifetime: int = _DEFAULT_LIFETIME,
    key_id: t.Optional[str] = None,
) -> str:
    """Create a service auth token for one call.

    Args:
        iss: DID that makes the call.
        aud: DID of the called service with its service ID, such as ``did:web:api.example.com#my_app``.
        lxm: NSID of the called method.
        private_key: P-256 or secp256k1 key. The DID document of the issuer has its public key.
        lifetime: Lifetime of the token in seconds.
        key_id: ID of the key in the DID document, such as ``#my_key``. The receiver assumes ``#atproto`` without it.

    Returns:
        :obj:`str`: Token.

    Raises:
        :class:`ValueError`: The issuer, the audience, the method or the lifetime is invalid.
        :class:`atproto_crypto.exceptions.UnsupportedKeyTypeError`: The private key is on another curve.
    """
    if not is_did(iss) or not is_did(aud.partition('#')[0]):
        raise ValueError('`iss` must be a DID and `aud` a DID with an optional service ID')
    if not validate_nsid(lxm, soft_fail=True):
        raise ValueError('`lxm` must be an NSID')
    if lifetime < 1:
        raise ValueError('`lifetime` must be positive')

    issued_at = int(time.time())
    header = {'typ': 'JWT'} if key_id is None else {'typ': 'JWT', 'kid': key_id}
    payload = {
        'iss': iss,
        'aud': aud,
        'lxm': lxm,
        'iat': issued_at,
        'exp': issued_at + lifetime,
        'jti': secrets.token_hex(_JTI_SIZE),
    }

    return sign_jwt(header, payload, private_key)


class ServiceSession(httpx.Auth):
    """Signs every XRPC request with a fresh token. Works with synchronous and asynchronous clients.

    Requests outside of ``/xrpc/`` and those that already have an ``Authorization`` header are sent as they are.

    Example:
        >>> session = ServiceSession(iss=did, aud='did:web:api.example.com#my_app', private_key=private_key)
        >>> client = Client('https://api.example.com', Request(auth=session))

    Args:
        iss: DID of this service.
        aud: DID of the called service with its service ID.
        private_key: P-256 or secp256k1 key. The DID document of the issuer has its public key.
        lifetime: Lifetime of a token in seconds.
        key_id: ID of the key in the DID document. The receiver assumes ``#atproto`` without it.
    """

    def __init__(
        self,
        *,
        iss: str,
        aud: str,
        private_key: 'EllipticCurvePrivateKey',
        lifetime: int = _DEFAULT_LIFETIME,
        key_id: t.Optional[str] = None,
    ) -> None:
        self._iss = iss
        self._aud = aud
        self._private_key = private_key
        self._lifetime = lifetime
        self._key_id = key_id

    @te.override
    def auth_flow(self, request: httpx.Request) -> t.Generator[httpx.Request, httpx.Response, None]:
        match = _XRPC_PATH_REGEX.fullmatch(request.url.path)
        if match and 'Authorization' not in request.headers:
            token = create_service_jwt(
                iss=self._iss,
                aud=self._aud,
                lxm=match['nsid'],
                private_key=self._private_key,
                lifetime=self._lifetime,
                key_id=self._key_id,
            )
            request.headers['Authorization'] = f'Bearer {token}'

        yield request
