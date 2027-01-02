"""Authentication of services and accounts by service auth tokens."""

import asyncio
import copy
import hashlib
import re
import threading
import time
import typing as t
from dataclasses import dataclass, field

import typing_extensions as te
from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_crypto.did import get_did_key
from atproto_crypto.exceptions import MalformedPublicKeyError
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache
from atproto_identity.did.resolver import AsyncDidResolver, DidResolver
from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver

from atproto_server.auth._authorization import bearer_error, get_bearer_token
from atproto_server.auth._issuers import Issuers
from atproto_server.auth.base import AsyncAuth, Auth
from atproto_server.auth.jwt import (
    JwtPayload,
    _check_token,
    _get_audiences,
    _JwtRequirements,
    _SignedToken,
    _split_service_id,
    _verify_token_flow,
)
from atproto_server.auth.replay import AsyncReplayStore, ReplayStore
from atproto_server.exceptions import (
    AuthRequiredError,
    InvalidTokenError,
    TokenExpiredSignatureError,
    TokenImmatureSignatureError,
    TokenInvalidAudienceError,
    TokenInvalidIssuerError,
    TokenInvalidMethodError,
    TokenInvalidSignatureError,
    TokenInvalidTypeError,
    TokenLifetimeTooLongError,
)

if t.TYPE_CHECKING:
    from atproto_core.did_doc import DidDocument

    from atproto_server.http import XrpcRequest

_DEFAULT_MAX_AGE: t.Final = 5 * 60
_DEFAULT_LEEWAY: t.Final = 10
_DEFAULT_LOOKUPS_PER_MINUTE: t.Final = 3000
_DEFAULT_REFETCHES_PER_MINUTE: t.Final = 600

_ACCOUNT_KEY_ID: t.Final = '#atproto'
_LABELER_KEY_ID: t.Final = '#atproto_label'
_LABELER_SERVICE_ID: t.Final = 'atproto_labeler'

_DID_PLC_REGEX: t.Final = re.compile(r'did:plc:[a-z2-7]{24}')
_DID_WEB_PREFIX: t.Final = 'did:web:'
_KEY_ID_REGEX: t.Final = re.compile(r'#[A-Za-z0-9._-]+')

_INVALID_TOKEN: t.Final = ('BadJwt', 'Invalid token')
_REFUSALS: t.Final[t.Dict[t.Type[InvalidTokenError], t.Tuple[str, str]]] = {
    TokenInvalidTypeError: ('BadJwtType', 'Invalid type of the token'),
    TokenInvalidIssuerError: ('BadJwtIss', 'Invalid issuer of the token'),
    TokenInvalidAudienceError: ('InvalidAudience', 'The token is for another audience'),
    TokenInvalidMethodError: ('BadJwtLexiconMethod', 'The token is not for this method'),
    TokenExpiredSignatureError: ('JwtExpired', 'The token is expired'),
    TokenImmatureSignatureError: ('JwtNotYetValid', 'The token is not valid yet'),
    TokenLifetimeTooLongError: ('JwtTooOld', 'The token lives too long'),
    TokenInvalidSignatureError: ('BadJwtSignature', 'Invalid signature of the token'),
}


@dataclass(frozen=True)
class ServiceCredentials:
    """Caller that a service auth token proves.

    Attributes:
        did: DID of the caller, without a service ID.
        key_id: Key of the DID document that signed the token, such as ``#atproto``.
        claims: Claims of the token.
        did_doc: DID document of the caller.
    """

    did: str
    key_id: str
    claims: JwtPayload = field(repr=False)
    did_doc: 'DidDocument' = field(repr=False)


def _refuse(error: InvalidTokenError) -> AuthRequiredError:
    code, message = next((_REFUSALS[cls] for cls in type(error).__mro__ if cls in _REFUSALS), _INVALID_TOKEN)
    return bearer_error(message, code)


def _get_issuer(token: _SignedToken, allow_service: bool) -> t.Tuple[str, t.Optional[str]]:
    did, service = _split_service_id(token.iss)
    if not _DID_PLC_REGEX.fullmatch(did) and not did.startswith(_DID_WEB_PREFIX):
        raise TokenInvalidIssuerError('Unsupported DID method of the issuer')
    if service is not None and not allow_service:
        raise TokenInvalidIssuerError('The issuer must be a bare DID')

    return did, service


def _get_key_id(token: _SignedToken, service: t.Optional[str], key_ids: t.FrozenSet[str]) -> str:
    is_labeler = service == _LABELER_SERVICE_ID
    key_id = token.header.get('kid', _LABELER_KEY_ID if is_labeler else _ACCOUNT_KEY_ID)
    if not isinstance(key_id, str) or key_id not in key_ids or (key_id == _LABELER_KEY_ID) != is_labeler:
        raise bearer_error('The token is signed with a key that is not accepted', 'BadJwtKeyId')

    return key_id


def _get_signing_key(document: 'DidDocument', key_id: str) -> str:
    names = {key_id, f'{document.id}{key_id}'}
    method = next((method for method in document.verification_method or () if method.id in names), None)
    if method is None or not method.public_key_multibase:
        raise TokenInvalidSignatureError('The issuer has no such key')

    try:
        signing_key = get_did_key(method.type, method.public_key_multibase)
    except MalformedPublicKeyError as e:
        raise TokenInvalidSignatureError('Malformed key of the issuer') from e

    if signing_key is None:
        raise TokenInvalidSignatureError('Unsupported type of the key of the issuer')

    return signing_key


class _ServiceAuthBase:
    def __init__(
        self,
        audience: t.Union[str, t.Collection[str]],
        issuers: Issuers,
        max_age: int,
        leeway: int,
        allow_issuer_service: bool,
        key_ids: t.Collection[str],
        replay_store: t.Union[ReplayStore, AsyncReplayStore, None],
    ) -> None:
        if audience is None:
            raise ValueError('`audience` is required')
        if isinstance(key_ids, str) or not key_ids or not all(map(_KEY_ID_REGEX.fullmatch, key_ids)):
            raise ValueError('`key_ids` must be a list of key IDs such as "#atproto"')
        if max_age < 1 or leeway < 0:
            raise ValueError('`max_age` must be positive and `leeway` must not be negative')

        self._audiences = _get_audiences(audience, 'audience')
        for value in self._audiences:
            _split_service_id(value)

        self._issuers = issuers
        self._max_age = max_age
        self._leeway = leeway
        self._allow_issuer_service = allow_issuer_service
        self._key_ids = frozenset(key_ids)
        self._replay_store = replay_store

    @property
    def audiences(self) -> t.FrozenSet[str]:
        """Accepted audiences."""
        return self._audiences

    def _with_resolver(self, resolver: t.Union[BaseResolver, AsyncBaseResolver]) -> te.Self:
        auth = copy.copy(self)
        auth._issuers = self._issuers.with_resolver(resolver)
        return auth

    def _authenticate_flow(self, request: 'XrpcRequest', nsid: str) -> Flow[ServiceCredentials]:
        if not nsid:
            raise ValueError('`nsid` must not be empty')

        jwt = get_bearer_token(request)
        try:
            return (yield from self._verify_flow(jwt, nsid))
        except InvalidTokenError as e:
            raise _refuse(e) from e

    def _verify_flow(self, jwt: str, nsid: str) -> Flow[ServiceCredentials]:
        token = _check_token(jwt, _JwtRequirements(self._audiences, nsid, self._leeway, self._max_age))
        did, service = _get_issuer(token, self._allow_issuer_service)
        key_id = _get_key_id(token, service, self._key_ids)
        replay_key = None if self._replay_store is None else _get_replay_key(did, token.payload)

        document = yield from self._issuers.get_flow(did)

        def get_signing_key(force_refresh: bool) -> Flow[str]:
            nonlocal document
            if force_refresh:
                document = yield from self._issuers.refetch_flow(did, document)

            return _get_signing_key(document, key_id)

        yield from _verify_token_flow(token, get_signing_key)

        if self._replay_store is not None and replay_key is not None:
            expires_at = (token.payload.exp or 0) + self._leeway
            is_new: bool = yield call(self._replay_store.add, replay_key, expires_at)
            if not is_new:
                raise bearer_error('The token was already used', 'NonceNotUnique')
            # the store may have forgotten the token if it expired in the meantime
            if expires_at < time.time():
                raise TokenExpiredSignatureError('Signature has expired')

        return ServiceCredentials(did=did, key_id=key_id, claims=token.payload, did_doc=document)


def _get_replay_key(did: str, payload: JwtPayload) -> str:
    if not payload.jti:
        raise bearer_error('The token has no ID (jti)', 'MissingJti')

    return hashlib.sha256(f'{did} {payload.jti}'.encode()).hexdigest()


class ServiceAuth(_ServiceAuthBase, Auth[ServiceCredentials]):
    """Accepts service auth tokens: short-lived tokens that an account or a service signs for one method.

    Args:
        audience: DID of this service, or several values, of which one must match exactly. Accept both
            ``did:web:example.com`` and ``did:web:example.com#my_app``: today a PDS names only the DID in the tokens
            of its users, and the form with the service ID is where the protocol goes.
        resolver: DID resolver, such as :attr:`atproto.IdResolver.did`. It should have a cache.
            By default, documents are cached in memory.
        max_age: The longest time in seconds that a token may still be valid for, or may have been issued ago.
        leeway: Allowed difference of clocks in seconds.
        allow_issuer_service: Whether the issuer may carry a service ID, such as ``did:plc:abc#atproto_labeler``.
            A labeler signs such tokens with ``#atproto_label``, which must be in ``key_ids``.
        key_ids: Keys of the DID document that may sign tokens.
        replay_store: Refuses tokens that were already used, and tokens without an ID (``jti``).
        lookups_per_minute: Number of callers seen for the first time that may be resolved per minute.
        refetches_per_minute: Number of DID documents that may be fetched again per minute because a signature
            does not match. One document is fetched again at most once a minute.

    Raises:
        :class:`ValueError`: An argument is empty or malformed.
        :class:`TypeError`: The resolver or the store is asynchronous.
    """

    def __init__(
        self,
        audience: t.Union[str, t.Collection[str]],
        *,
        resolver: t.Optional[BaseResolver] = None,
        max_age: int = _DEFAULT_MAX_AGE,
        leeway: int = _DEFAULT_LEEWAY,
        allow_issuer_service: bool = False,
        key_ids: t.Collection[str] = (_ACCOUNT_KEY_ID,),
        replay_store: t.Optional[ReplayStore] = None,
        lookups_per_minute: int = _DEFAULT_LOOKUPS_PER_MINUTE,
        refetches_per_minute: int = _DEFAULT_REFETCHES_PER_MINUTE,
    ) -> None:
        if resolver is None:
            resolver = DidResolver(cache=DidInMemoryCache())
        if not isinstance(resolver, BaseResolver):
            raise TypeError('`resolver` must be a synchronous DID resolver, such as `IdResolver().did`')
        if replay_store is not None and not isinstance(replay_store, ReplayStore):
            raise TypeError('`replay_store` must be a ReplayStore')

        issuers = Issuers(resolver, threading.Lock, lookups_per_minute, refetches_per_minute)
        super().__init__(audience, issuers, max_age, leeway, allow_issuer_service, key_ids, replay_store)

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> ServiceCredentials:
        return run_flow(self._authenticate_flow(request, nsid))

    def with_resolver(self, resolver: BaseResolver) -> te.Self:
        """Get the same authentication with another DID resolver, such as one for tests."""
        return self._with_resolver(resolver)


class AsyncServiceAuth(_ServiceAuthBase, AsyncAuth[ServiceCredentials]):
    """Accepts service auth tokens: short-lived tokens that an account or a service signs for one method.

    Args:
        audience: DID of this service, or several values, of which one must match exactly. Accept both
            ``did:web:example.com`` and ``did:web:example.com#my_app``: today a PDS names only the DID in the tokens
            of its users, and the form with the service ID is where the protocol goes.
        resolver: DID resolver, such as :attr:`atproto.AsyncIdResolver.did`. It should have a cache.
            By default, documents are cached in memory.
        max_age: The longest time in seconds that a token may still be valid for, or may have been issued ago.
        leeway: Allowed difference of clocks in seconds.
        allow_issuer_service: Whether the issuer may carry a service ID, such as ``did:plc:abc#atproto_labeler``.
            A labeler signs such tokens with ``#atproto_label``, which must be in ``key_ids``.
        key_ids: Keys of the DID document that may sign tokens.
        replay_store: Refuses tokens that were already used, and tokens without an ID (``jti``).
        lookups_per_minute: Number of callers seen for the first time that may be resolved per minute.
        refetches_per_minute: Number of DID documents that may be fetched again per minute because a signature
            does not match. One document is fetched again at most once a minute.

    Raises:
        :class:`ValueError`: An argument is empty or malformed.
        :class:`TypeError`: The resolver or the store is synchronous.
    """

    def __init__(
        self,
        audience: t.Union[str, t.Collection[str]],
        *,
        resolver: t.Optional[AsyncBaseResolver] = None,
        max_age: int = _DEFAULT_MAX_AGE,
        leeway: int = _DEFAULT_LEEWAY,
        allow_issuer_service: bool = False,
        key_ids: t.Collection[str] = (_ACCOUNT_KEY_ID,),
        replay_store: t.Optional[AsyncReplayStore] = None,
        lookups_per_minute: int = _DEFAULT_LOOKUPS_PER_MINUTE,
        refetches_per_minute: int = _DEFAULT_REFETCHES_PER_MINUTE,
    ) -> None:
        if resolver is None:
            resolver = AsyncDidResolver(cache=AsyncDidInMemoryCache())
        if not isinstance(resolver, AsyncBaseResolver):
            raise TypeError('`resolver` must be an asynchronous DID resolver, such as `AsyncIdResolver().did`')
        if replay_store is not None and not isinstance(replay_store, AsyncReplayStore):
            raise TypeError('`replay_store` must be an AsyncReplayStore')

        issuers = Issuers(resolver, asyncio.Lock, lookups_per_minute, refetches_per_minute)
        super().__init__(audience, issuers, max_age, leeway, allow_issuer_service, key_ids, replay_store)

    @te.override
    async def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> ServiceCredentials:
        return await run_flow_async(self._authenticate_flow(request, nsid))

    def with_resolver(self, resolver: AsyncBaseResolver) -> te.Self:
        """Get the same authentication with another DID resolver, such as one for tests."""
        return self._with_resolver(resolver)
