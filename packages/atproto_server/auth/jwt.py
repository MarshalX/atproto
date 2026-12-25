import binascii
import re
import typing as t
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core.uri.space import is_did
from atproto_crypto.consts import DID_KEY_PREFIX, P256_JWT_ALG, SECP256K1_JWT_ALG
from atproto_crypto.did import get_multikey_alg
from atproto_crypto.verify import verify_signature
from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic_core import from_json

from atproto_server.auth.utils import base64url_decode, force_bytes
from atproto_server.exceptions import (
    TokenDecodeError,
    TokenExpiredSignatureError,
    TokenImmatureSignatureError,
    TokenInvalidAlgorithmError,
    TokenInvalidAudienceError,
    TokenInvalidIssuerError,
    TokenInvalidMethodError,
    TokenInvalidSignatureError,
    TokenInvalidTypeError,
    TokenLifetimeTooLongError,
    TokenMissingExpirationError,
)

GetSigningKeyCallback = t.Callable[[str, bool], str]
GetSigningKeyCallbackAsync = t.Callable[[str, bool], t.Coroutine[t.Any, t.Any, str]]

_SUPPORTED_ALGS: t.Final = frozenset({P256_JWT_ALG, SECP256K1_JWT_ALG})
_FORBIDDEN_TYPES: t.Final = frozenset({'at+jwt', 'refresh+jwt', 'dpop+jwt'})
_MEDIA_TYPE_PREFIX: t.Final = 'application/'
_SERVICE_ID_REGEX: t.Final = re.compile(r'[A-Za-z0-9._-]+')
_MAX_QUOTED_LEN: t.Final = 64


class _Omitted(Enum):
    """Default of an argument that must be told apart from an explicit ``None``."""

    OMITTED = 'omitted'


_OMITTED: t.Final = _Omitted.OMITTED


class JwtPayload(BaseModel):
    """The payload of the JWT.

    Based on https://www.rfc-editor.org/rfc/rfc7519#section-4.1
    """

    model_config = ConfigDict(extra='allow', strict=True)

    iss: t.Optional[str] = None  #: Issuer (DID).
    sub: t.Optional[str] = None  #: Subject (DID).
    aud: t.Optional[t.Union[str, t.List[str]]] = None  #: Audience (DID).
    jti: t.Optional[str] = None  #: JWT ID. Presented in Refresh Token.
    nbf: t.Optional[int] = None  #: Not Before.
    exp: t.Optional[int] = None  #: Expiration Time.
    iat: t.Optional[int] = None  #: Issued At.
    scope: t.Optional[str] = None  #: Scope. ATProto specific.
    lxm: t.Optional[str] = None  #: Lexicon method (NSID) that the token is issued for. ATProto specific.


def _quote(value: object) -> str:
    """Quote a value of a token in an error message."""
    quoted = repr(value)
    return quoted if len(quoted) <= _MAX_QUOTED_LEN else f'{quoted[:_MAX_QUOTED_LEN]}...'


def _decode_segment(segment: bytes, name: str) -> bytes:
    try:
        return base64url_decode(segment)
    except binascii.Error as e:
        raise TokenDecodeError(f'Invalid {name} encoding: {e}') from e


def _decode_json_object(data: t.Union[str, bytes], name: str) -> t.Dict[str, t.Any]:
    try:
        decoded = from_json(data, allow_inf_nan=False)
    except ValueError as e:
        raise TokenDecodeError(f'Invalid {name} string: {e}') from e

    if not isinstance(decoded, dict):
        raise TokenDecodeError(f'Invalid {name} string: must be a json object')

    return decoded


def parse_jwt(jwt: t.Union[str, bytes]) -> t.Tuple[bytes, bytes, t.Dict[str, t.Any], bytes]:
    """Parse the given JWT.

    Args:
        jwt: The JWT to parse.

    Returns:
        :obj:`tuple` of :obj:`bytes`, :obj:`bytes`, :obj:`dict`, :obj:`bytes`:
        The parsed JWT: payload, signing input, header, signature.

    Raises:
        TokenDecodeError: If the given JWT is malformed.
    """
    try:
        segments = force_bytes(jwt).split(b'.')
    except UnicodeEncodeError as e:
        raise TokenDecodeError('Invalid characters in the token') from e

    if len(segments) != 3:
        raise TokenDecodeError(f'Invalid number of segments: expected 3, got {len(segments)}')

    header_segment, payload_segment, signature_segment = segments

    header = _decode_json_object(_decode_segment(header_segment, 'header'), 'header')
    payload = _decode_segment(payload_segment, 'payload')
    signature = _decode_segment(signature_segment, 'signature')

    return payload, header_segment + b'.' + payload_segment, header, signature


def decode_jwt_payload(payload: t.Union[str, bytes]) -> JwtPayload:
    """Decode the given JWT payload.

    Args:
        payload: The JWT payload to decode.

    Returns:
        :obj:`JwtPayload`: The decoded payload of the given JWT.

    Raises:
        TokenDecodeError: If the payload is not a JSON object or a claim has a wrong type.
    """
    plain_payload = _decode_json_object(payload, 'payload')

    try:
        return JwtPayload.model_validate(plain_payload)
    except ValidationError as e:
        error = e.errors(include_url=False, include_context=False, include_input=False)[0]
        raise TokenDecodeError(f'Invalid claim {error["loc"][0]}: {error["msg"]}') from None


def get_jwt_payload(jwt: str) -> JwtPayload:
    """Return the payload of the given JWT.

    Args:
        jwt: The JWT to get the payload from.

    Returns:
        :obj:`JwtPayload`: The payload of the given JWT.
    """
    payload, *_ = parse_jwt(jwt)
    return decode_jwt_payload(payload)


def _validate_exp(
    exp: int,
    now: float,
    leeway: float,
) -> None:
    if exp <= (now - leeway):
        raise TokenExpiredSignatureError('Signature has expired')


def _validate_iat(
    iat: int,
    now: float,
    leeway: float,
) -> None:
    if iat > (now + leeway):
        raise TokenImmatureSignatureError('The token is not yet valid (iat)')


def _validate_nbf(
    nbf: int,
    now: float,
    leeway: float,
) -> None:
    if nbf > (now + leeway):
        raise TokenImmatureSignatureError('The token is not yet valid (nbf)')


def _get_now() -> float:
    return datetime.now(tz=timezone.utc).timestamp()


def validate_jwt_payload(payload: JwtPayload, leeway: int = 0) -> None:
    """Validate the time claims of the given JWT payload.

    Note:
        A claim that the payload does not have is not checked.

    Args:
        payload: The JWT payload to validate.
        leeway: The leeway in seconds to accept when verifying time claims (exp, iat, nbf).

    Returns:
        :obj:`None`: The payload is valid.

    Raises:
        TokenExpiredSignatureError: If the given JWT is expired.
        TokenImmatureSignatureError: If the given JWT is immature.
    """
    now = _get_now()

    if payload.exp is not None:
        _validate_exp(payload.exp, now, leeway)
    if payload.iat is not None:
        _validate_iat(payload.iat, now, leeway)
    if payload.nbf is not None:
        _validate_nbf(payload.nbf, now, leeway)


@dataclass(frozen=True)
class _JwtRequirements:
    """What a token must satisfy besides a valid signature. A check set to ``None`` is skipped."""

    audiences: t.Optional[t.FrozenSet[str]]
    lxm: t.Optional[str]
    leeway: int
    max_age: t.Optional[int]


def _warn_omitted(name: str) -> None:
    warnings.warn(
        f'`{name}` will become a required argument in the next release. '
        f'Pass the expected value, or `{name}=None` to skip the check.',
        DeprecationWarning,
        stacklevel=4,
    )


def _get_audiences(audience: t.Union[str, t.Collection[str]], name: str) -> t.FrozenSet[str]:
    audiences = frozenset({audience} if isinstance(audience, str) else audience)
    if not audiences or '' in audiences:
        raise ValueError(f'`{name}` must not be empty')

    return audiences


def _get_requirements(
    own_did: t.Union[str, t.Collection[str], _Omitted, None],
    lxm: t.Union[str, _Omitted, None],
    leeway: int,
    max_age: t.Optional[int],
) -> _JwtRequirements:
    if own_did is _OMITTED:
        _warn_omitted('own_did')
        own_did = None
    if lxm is _OMITTED:
        _warn_omitted('lxm')
        lxm = None

    if lxm == '':
        raise ValueError('`lxm` must not be empty')

    audiences = None if own_did is None else _get_audiences(own_did, 'own_did')
    return _JwtRequirements(audiences=audiences, lxm=lxm, leeway=leeway, max_age=max_age)


def _validate_crit(header: t.Dict[str, t.Any]) -> None:
    if 'crit' in header:
        raise TokenDecodeError('Invalid header: critical extensions (crit) are not supported')


def _validate_typ(header: t.Dict[str, t.Any]) -> None:
    if 'typ' not in header:
        return

    typ = header['typ']
    if not isinstance(typ, str):
        raise TokenDecodeError('Invalid header: typ must be a string')

    if typ.lower().removeprefix(_MEDIA_TYPE_PREFIX) in _FORBIDDEN_TYPES:
        raise TokenInvalidTypeError(f'Invalid token type "{typ}"')


def _get_alg(header: t.Dict[str, t.Any]) -> str:
    alg = header.get('alg')
    if not isinstance(alg, str) or alg not in _SUPPORTED_ALGS:
        raise TokenInvalidAlgorithmError(f'Missing or unsupported signature algorithm: {_quote(alg)}')

    return alg


def _validate_max_age(exp: int, iat: t.Optional[int], max_age: int, leeway: int) -> None:
    now = _get_now()
    limit = max_age + leeway

    if exp > now + limit:
        raise TokenLifetimeTooLongError(f'The token expires in more than {max_age} seconds')
    if iat is not None and iat < now - limit:
        raise TokenLifetimeTooLongError(f'The token was issued more than {max_age} seconds ago')


def _validate_aud(aud: t.Union[str, t.List[str], None], audiences: t.FrozenSet[str]) -> None:
    token_audiences = [aud] if isinstance(aud, str) else aud or []
    if audiences.isdisjoint(token_audiences):
        raise TokenInvalidAudienceError('Invalid audience')


def _validate_lxm(lxm: t.Optional[str], expected_lxm: str) -> None:
    if lxm != expected_lxm:
        raise TokenInvalidMethodError(f'Missing or invalid lexicon method (lxm). Expected "{expected_lxm}"')


def _split_service_id(value: str) -> t.Tuple[str, t.Optional[str]]:
    """Split a DID that may carry the ID of a service, such as ``did:web:example.com#svc``.

    Raises:
        ValueError: If the value has another form.
    """
    did, separator, service = value.partition('#')
    if not is_did(did) or (separator and not _SERVICE_ID_REGEX.fullmatch(service)):
        raise ValueError('Expected a DID with an optional service ID')

    return did, service or None


def _get_iss(payload: JwtPayload) -> str:
    if payload.iss is None:
        raise TokenInvalidIssuerError('Missing issuer (iss)')

    try:
        _split_service_id(payload.iss)
    except ValueError as e:
        raise TokenInvalidIssuerError(f'Invalid issuer (iss). {e}') from e

    return payload.iss


def _validate_claims(payload: JwtPayload, requirements: _JwtRequirements) -> None:
    if payload.exp is None:
        raise TokenMissingExpirationError('Missing expiration time (exp)')

    validate_jwt_payload(payload, requirements.leeway)

    if requirements.max_age is not None:
        _validate_max_age(payload.exp, payload.iat, requirements.max_age, requirements.leeway)
    if requirements.audiences is not None:
        _validate_aud(payload.aud, requirements.audiences)
    if requirements.lxm is not None:
        _validate_lxm(payload.lxm, requirements.lxm)


def _get_key_alg(signing_key: str) -> str:
    try:
        return get_multikey_alg(signing_key.removeprefix(DID_KEY_PREFIX))
    except Exception as e:
        raise TokenInvalidSignatureError('Invalid signing key of the issuer') from e


def _verify_signature(signing_key: str, signing_input: bytes, signature: bytes) -> bool:
    try:
        return verify_signature(signing_key, signing_input, signature)
    except Exception as e:
        raise TokenInvalidSignatureError('Could not verify JWT signature') from e


def _validate_signature(signing_key: str, alg: str, signing_input: bytes, signature: bytes) -> None:
    key_alg = _get_key_alg(signing_key)
    if key_alg != alg:
        raise TokenInvalidAlgorithmError(f'Algorithm {alg} does not match the signing key. Expected {key_alg}')

    if not _verify_signature(signing_key, signing_input, signature):
        raise TokenInvalidSignatureError('Invalid signature')


@dataclass(frozen=True)
class _SignedToken:
    """Token that satisfies the requirements. Its signature is not verified."""

    header: t.Dict[str, t.Any]
    payload: JwtPayload
    iss: str
    alg: str
    signing_input: bytes = field(repr=False)
    signature: bytes = field(repr=False)


def _check_token(jwt: str, requirements: _JwtRequirements) -> _SignedToken:
    plain_payload, signing_input, header, signature = parse_jwt(jwt)
    _validate_crit(header)
    _validate_typ(header)
    alg = _get_alg(header)

    payload = decode_jwt_payload(plain_payload)
    _validate_claims(payload, requirements)

    return _SignedToken(header, payload, _get_iss(payload), alg, signing_input, signature)


def _verify_token_flow(token: _SignedToken, get_signing_key: t.Callable[[bool], Flow[str]]) -> Flow[None]:
    """Verify the signature, once more with a fresh key when the first one does not fit.

    Args:
        token: Token to verify.
        get_signing_key: Gets the key of the issuer, bypassing caches when called with ``True``.
    """
    signing_key: t.Optional[str] = None
    try:
        signing_key = yield from get_signing_key(False)
        _validate_signature(signing_key, token.alg, token.signing_input, token.signature)
    except TokenInvalidSignatureError:
        fresh_signing_key = yield from get_signing_key(True)
        if fresh_signing_key == signing_key:
            raise

        _validate_signature(fresh_signing_key, token.alg, token.signing_input, token.signature)


def _verify_jwt_flow(
    jwt: str,
    get_signing_key_callback: t.Union[GetSigningKeyCallback, GetSigningKeyCallbackAsync],
    requirements: _JwtRequirements,
) -> Flow[JwtPayload]:
    token = _check_token(jwt, requirements)

    def get_signing_key(force_refresh: bool) -> Flow[str]:
        signing_key: str = yield call(get_signing_key_callback, token.iss, force_refresh)
        return signing_key

    yield from _verify_token_flow(token, get_signing_key)
    return token.payload


def verify_jwt(
    jwt: str,
    get_signing_key_callback: GetSigningKeyCallback,
    own_did: t.Union[str, t.Collection[str], _Omitted, None] = _OMITTED,
    leeway: int = 0,
    *,
    lxm: t.Union[str, _Omitted, None] = _OMITTED,
    max_age: t.Optional[int] = None,
) -> JwtPayload:
    """Verify the given JWT.

    Args:
        jwt: The JWT to verify.
        get_signing_key_callback: The callback to get the signing key of an issuer (iss). The issuer is a DID that may
            carry a service ID, such as ``did:plc:abc#svc``. The callback is called again with ``True``, to bypass
            a cache, when the first key does not verify the signature.
        own_did: The accepted audience (aud), or several of them. One must match exactly: a bare DID does not match
            the same DID with a service fragment. ``None`` skips the check. Omitting it is deprecated.
        leeway: The leeway in seconds to accept when verifying time claims (exp, iat, nbf).
        lxm: The NSID of the called method (lxm). ``None`` skips the check. Omitting it is deprecated.
        max_age: The longest time in seconds that the token may still be valid for, or may have been issued ago.
            Not limited by default.

    Returns:
        :obj:`JwtPayload`: The payload of the given JWT.

    Raises:
        TokenDecodeError: If the given JWT is invalid.
        TokenInvalidTypeError: If the given JWT is an OAuth access token, a refresh token or a DPoP proof.
        TokenInvalidAlgorithmError: If the algorithm is missing, not supported or does not match the signing key.
        TokenMissingExpirationError: If the given JWT has no expiration time.
        TokenExpiredSignatureError: If the given JWT is expired.
        TokenImmatureSignatureError: If the given JWT is immature.
        TokenLifetimeTooLongError: If the given JWT exceeds ``max_age``.
        TokenInvalidAudienceError: If the given JWT has invalid audience.
        TokenInvalidMethodError: If the given JWT is issued for another method.
        TokenInvalidIssuerError: If the issuer is missing or is not a DID with an optional service ID.
        TokenInvalidSignatureError: If the given JWT has invalid signature.
        ValueError: If ``own_did`` or ``lxm`` is empty.
    """
    requirements = _get_requirements(own_did, lxm, leeway, max_age)
    return run_flow(_verify_jwt_flow(jwt, get_signing_key_callback, requirements))


async def verify_jwt_async(
    jwt: str,
    get_signing_key_callback: GetSigningKeyCallbackAsync,
    own_did: t.Union[str, t.Collection[str], _Omitted, None] = _OMITTED,
    leeway: int = 0,
    *,
    lxm: t.Union[str, _Omitted, None] = _OMITTED,
    max_age: t.Optional[int] = None,
) -> JwtPayload:
    """Asynchronously verify the given JWT.

    Args:
        jwt: The JWT to verify.
        get_signing_key_callback: The callback to get the signing key of an issuer (iss). The issuer is a DID that may
            carry a service ID, such as ``did:plc:abc#svc``. The callback is called again with ``True``, to bypass
            a cache, when the first key does not verify the signature.
        own_did: The accepted audience (aud), or several of them. One must match exactly: a bare DID does not match
            the same DID with a service fragment. ``None`` skips the check. Omitting it is deprecated.
        leeway: The leeway in seconds to accept when verifying time claims (exp, iat, nbf).
        lxm: The NSID of the called method (lxm). ``None`` skips the check. Omitting it is deprecated.
        max_age: The longest time in seconds that the token may still be valid for, or may have been issued ago.
            Not limited by default.

    Returns:
        :obj:`JwtPayload`: The payload of the given JWT.

    Raises:
        TokenDecodeError: If the given JWT is invalid.
        TokenInvalidTypeError: If the given JWT is an OAuth access token, a refresh token or a DPoP proof.
        TokenInvalidAlgorithmError: If the algorithm is missing, not supported or does not match the signing key.
        TokenMissingExpirationError: If the given JWT has no expiration time.
        TokenExpiredSignatureError: If the given JWT is expired.
        TokenImmatureSignatureError: If the given JWT is immature.
        TokenLifetimeTooLongError: If the given JWT exceeds ``max_age``.
        TokenInvalidAudienceError: If the given JWT has invalid audience.
        TokenInvalidMethodError: If the given JWT is issued for another method.
        TokenInvalidIssuerError: If the issuer is missing or is not a DID with an optional service ID.
        TokenInvalidSignatureError: If the given JWT has invalid signature.
        ValueError: If ``own_did`` or ``lxm`` is empty.
    """
    requirements = _get_requirements(own_did, lxm, leeway, max_age)
    return await run_flow_async(_verify_jwt_flow(jwt, get_signing_key_callback, requirements))
