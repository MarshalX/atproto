"""Accounts that exist only in tests."""

import base64
import hashlib
import secrets
import time
import typing as t

import typing_extensions as te
from atproto_core.did_doc import DidDocument
from atproto_core.uri.space import is_did
from atproto_crypto.did import private_key_to_did_key
from atproto_crypto.jws import sign_jwt
from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver
from cryptography.hazmat.primitives.asymmetric import ec

_DID_KEY_PREFIX: t.Final = 'did:key:'
_DID_PLC_ID_LENGTH: t.Final = 24
_TOKEN_LIFETIME: t.Final = 60
_CONTEXTS: t.Final = ('https://www.w3.org/ns/did/v1', 'https://w3id.org/security/multikey/v1')


class Identity:
    """Account with a DID, a handle and a signing key. Create it with :meth:`Identities.create`.

    Attributes:
        did: DID of the account.
        handle: Handle of the account.
        signing_key: Private key behind ``#atproto`` in the DID document.
        identities: Collection that resolves the DID.
    """

    def __init__(
        self, did: str, handle: str, signing_key: ec.EllipticCurvePrivateKey, identities: 'Identities'
    ) -> None:
        self.did = did
        self.handle = handle
        self.signing_key = signing_key
        self.identities = identities

    @property
    def did_doc(self) -> DidDocument:
        """DID document, as a resolver returns it."""
        return self.identities.resolver.ensure_resolve(self.did)

    def create_service_token(self, audience: str, lxm: str, *, lifetime: int = _TOKEN_LIFETIME) -> str:
        """Sign a service auth token.

        Args:
            audience: DID of the called service, usually with its service ID.
            lxm: Method that the token is for.
            lifetime: Seconds until the token expires. It is already expired when negative.

        Returns:
            :obj:`str`: Token for the header ``Authorization: Bearer``.
        """
        now = int(time.time())
        claims = {
            'iss': self.did,
            'aud': audience,
            'lxm': lxm,
            'iat': now + min(lifetime, 0),
            'exp': now + lifetime,
            'jti': secrets.token_hex(16),
        }
        return sign_jwt({'typ': 'JWT'}, claims, self.signing_key)

    @te.override
    def __repr__(self) -> str:
        return f'Identity({self.handle}, {self.did})'


class Identities:
    """Accounts whose DIDs resolve without a network.

    Attributes:
        resolver: DID resolver for synchronous code, such as ``ServiceAuth(resolver=...)``.
        async_resolver: DID resolver for asynchronous code, such as ``AsyncServiceAuth(resolver=...)``.
    """

    def __init__(self) -> None:
        self._documents: t.Dict[str, t.Dict[str, t.Any]] = {}
        self.resolver: BaseResolver = _Resolver(self._documents)
        self.async_resolver: AsyncBaseResolver = _AsyncResolver(self._documents)

    def create(self, handle: str, *, did: t.Optional[str] = None, pds: str = 'https://pds.test') -> Identity:
        """Create an account.

        Args:
            handle: Handle of the account.
            did: DID of the account. By default, a ``did:plc`` that is always the same for the same handle.
            pds: URL of the PDS in the DID document.

        Raises:
            :class:`ValueError`: The DID is malformed or already exists.
        """
        did = derive_did(handle) if did is None else did
        if not is_did(did):
            raise ValueError(f'{did!r} is not a DID')
        if did in self._documents:
            raise ValueError(f'{did} already exists')

        signing_key = ec.generate_private_key(ec.SECP256K1())
        self._documents[did] = {
            '@context': list(_CONTEXTS),
            'id': did,
            'alsoKnownAs': [f'at://{handle}'],
            'verificationMethod': [
                {
                    'id': f'{did}#atproto',
                    'type': 'Multikey',
                    'controller': did,
                    'publicKeyMultibase': private_key_to_did_key(signing_key)[len(_DID_KEY_PREFIX) :],
                }
            ],
            'service': [{'id': '#atproto_pds', 'type': 'AtprotoPersonalDataServer', 'serviceEndpoint': pds}],
        }
        return Identity(did, handle, signing_key, self)

    def has(self, did: str) -> bool:
        """Check whether a DID belongs to an account, also to a deleted one."""
        return did in self._documents

    def is_handle_taken(self, handle: str, *, owner: t.Optional[str] = None) -> bool:
        """Check whether a DID document has a handle.

        Args:
            handle: Handle to look for.
            owner: DID that may have it.
        """
        alias = f'at://{handle}'.lower()
        return any(
            did != owner and alias in (name.lower() for name in document['alsoKnownAs'])
            for did, document in self._documents.items()
        )

    def release_handle(self, did: str) -> None:
        """Remove the handle from a DID document, so that another account can have it.

        Raises:
            :class:`KeyError`: There is no such account.
        """
        self._documents[did]['alsoKnownAs'] = []

    def set_pds(self, did: str, pds: str) -> None:
        """Change the URL of the PDS in a DID document.

        Raises:
            :class:`KeyError`: There is no such account.
        """
        self._documents[did]['service'][0]['serviceEndpoint'] = pds

    def set_handle(self, identity: Identity, handle: str) -> None:
        """Change the handle of an account and its DID document."""
        self._documents[identity.did]['alsoKnownAs'] = [f'at://{handle}']
        identity.handle = handle


def derive_did(text: str) -> str:
    """Get the ``did:plc`` that always belongs to a text."""
    digest = hashlib.sha256(text.encode()).digest()
    return f'did:plc:{base64.b32encode(digest).decode("ascii").lower()[:_DID_PLC_ID_LENGTH]}'


class _Resolver(BaseResolver):
    def __init__(self, documents: t.Mapping[str, t.Dict[str, t.Any]]) -> None:
        super().__init__()
        self._documents = documents

    @te.override
    def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        return self._documents.get(did)


class _AsyncResolver(AsyncBaseResolver):
    def __init__(self, documents: t.Mapping[str, t.Dict[str, t.Any]]) -> None:
        super().__init__()
        self._documents = documents

    @te.override
    async def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        return self._documents.get(did)
