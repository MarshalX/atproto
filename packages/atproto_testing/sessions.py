"""Accounts and sessions of the in-memory PDS."""

import secrets
import time
import typing as t
from dataclasses import dataclass

import typing_extensions as te
from atproto_crypto.jws import sign_jwt
from atproto_server.auth._authorization import get_bearer_token
from atproto_server.auth.base import Auth
from atproto_server.exceptions import InvalidRequestError, MissingCredentialsError
from cryptography.hazmat.primitives.asymmetric import ec

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcRequest

    from atproto_testing.identities import Identity

_REFRESH_GRACE: t.Final = 2 * 60 * 60

_TokenKind = t.Literal['access', 'refresh']
_SCOPES: t.Final[t.Dict[_TokenKind, str]] = {'access': 'com.atproto.access', 'refresh': 'com.atproto.refresh'}
_TYPES: t.Final[t.Dict[_TokenKind, str]] = {'access': 'at+jwt', 'refresh': 'refresh+jwt'}


AccountStatus = t.Literal['deactivated', 'takendown']


class Account:
    """Account of a :class:`MemoryPds`. Create it with :meth:`MemoryPds.create_account`.

    Attributes:
        identity: DID, handle and signing key.
        password: Password for ``client.login()``.
        email: Email address, which also works as a login.
        status: Why the account is not active, or :obj:`None`. Change it with :meth:`MemoryPds.set_status`.
    """

    def __init__(self, identity: 'Identity', password: str, email: t.Optional[str]) -> None:
        self.identity = identity
        self.password = password
        self.email = email
        self.status: t.Optional[AccountStatus] = None

    @property
    def did(self) -> str:
        """DID of the account."""
        return self.identity.did

    @property
    def handle(self) -> str:
        """Handle of the account."""
        return self.identity.handle

    @te.override
    def __repr__(self) -> str:
        return f'Account({self.handle}, {self.did})'


@dataclass(frozen=True)
class Token:
    """What is known about a token that was issued."""

    kind: _TokenKind
    did: str
    id: str
    expires_at: float


@dataclass
class _RefreshState:
    did: str
    expires_at: float
    next_id: t.Optional[str] = None


class Sessions:
    """Tokens of all accounts.

    Args:
        service_did: DID of the PDS.
        access_lifetime: Seconds until an access token expires.
        refresh_lifetime: Seconds until a refresh token expires.
    """

    def __init__(self, service_did: str, access_lifetime: float, refresh_lifetime: float) -> None:
        self.access_lifetime = access_lifetime
        self.refresh_lifetime = refresh_lifetime
        self._service_did = service_did
        self._key = ec.generate_private_key(ec.SECP256K1())
        self._tokens: t.Dict[str, Token] = {}
        self._refresh_states: t.Dict[str, _RefreshState] = {}

    def create(self, did: str, refresh_id: t.Optional[str] = None) -> t.Tuple[str, str]:
        """Issue an access token and a refresh token."""
        access_jwt, _ = self._issue('access', did, secrets.token_hex(16), self.access_lifetime)
        refresh_jwt, token = self._issue('refresh', did, refresh_id or secrets.token_hex(16), self.refresh_lifetime)
        self._refresh_states.setdefault(token.id, _RefreshState(did, token.expires_at))

        return access_jwt, refresh_jwt

    def rotate(self, token: Token) -> t.Tuple[str, str]:
        """Exchange a refresh token. For a while it still works, and leads to the same next token.

        Raises:
            :class:`InvalidRequestError`: The token was revoked.
        """
        now = time.time()
        state = self._refresh_states.get(token.id)
        if state is None or state.expires_at <= now:
            raise InvalidRequestError('Token has been revoked', error='ExpiredToken')

        state.expires_at = min(state.expires_at, now + _REFRESH_GRACE)
        state.next_id = state.next_id or secrets.token_hex(16)
        return self.create(state.did, state.next_id)

    def revoke(self, token: Token) -> None:
        """Revoke a refresh token. Access tokens stay valid until they expire."""
        self._refresh_states.pop(token.id, None)

    def revoke_all(self, did: str) -> None:
        """Revoke the refresh tokens of an account."""
        self._refresh_states = {key: state for key, state in self._refresh_states.items() if state.did != did}

    def find(self, jwt: str, kind: _TokenKind, *, allow_expired: bool = False) -> Token:
        """Get what is known about a token.

        Raises:
            :class:`InvalidRequestError`: The token is of another kind, expired, or was not issued here.
        """
        token = self._tokens.get(jwt)
        if token is None or token.kind != kind:
            raise InvalidRequestError('Token could not be verified', error='InvalidToken')
        if token.expires_at <= time.time() and not allow_expired:
            raise InvalidRequestError('Token has expired', error='ExpiredToken')

        return token

    def _issue(self, kind: _TokenKind, did: str, token_id: str, lifetime: float) -> t.Tuple[str, Token]:
        now = time.time()
        token = Token(kind, did, token_id, now + lifetime)
        claims = {
            'scope': _SCOPES[kind],
            'aud': self._service_did,
            'sub': did,
            'jti': token_id,
            'iat': int(now),
            'exp': int(token.expires_at),
        }
        jwt = sign_jwt({'typ': _TYPES[kind]}, claims, self._key)
        self._tokens[jwt] = token
        return jwt, token


class SessionAuth(Auth[Token]):
    """Accepts tokens of one kind."""

    def __init__(self, sessions: Sessions, kind: _TokenKind, *, allow_expired: bool = False) -> None:
        self._sessions = sessions
        self._kind: _TokenKind = kind
        self._allow_expired = allow_expired

    @te.override
    def authenticate(self, request: 'XrpcRequest', nsid: str, params: object = None) -> Token:
        try:
            jwt = get_bearer_token(request)
        except MissingCredentialsError as e:
            if self._kind == 'access' and 'authorization' in request.headers:
                raise InvalidRequestError('Unexpected authorization type', error='InvalidToken') from e

            raise MissingCredentialsError(error='AuthMissing') from e

        return self._sessions.find(jwt, self._kind, allow_expired=self._allow_expired)
