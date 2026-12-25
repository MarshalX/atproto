import asyncio
import time
import typing as t
import warnings

import pytest
import typing_extensions as te
from atproto_crypto.algs import P256, Secp256k1
from atproto_server.auth.jwt import (
    JwtPayload,
    decode_jwt_payload,
    get_jwt_payload,
    parse_jwt,
    validate_jwt_payload,
    verify_jwt,
    verify_jwt_async,
)
from atproto_server.auth.utils import base64url_encode
from atproto_server.exceptions import (
    InvalidTokenError,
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

from tests.test_atproto_server.auth.token_builder import AUD, ISS, LXM, Signer, build_jwt, encode_json, join_segments

_TEST_JWT_EXPIRED = 'eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NksifQ.eyJpc3MiOiJkaWQ6cGxjOmt2d3ZjbjVpcWZvb29wbXl6dmI0cXpiYSIsImF1ZCI6ImRpZDp3ZWI6ZmVlZC5hdHByb3RvLmJsdWUiLCJleHAiOjE3MDQ4NDExMzh9.50SlT6vw26HsDXVDM4D2D53_Dvzd6bjp3TDc5EyDVD4ob9i3EEB7fmaKE0XR4egMS9Kf9eMdVqH5gJNCaIah4Q'  # noqa: E501
# exp in 2033
_TEST_JWT_INVALID_SIGN = 'eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NksifQ.eyJpc3MiOiJkaWQ6cGxjOmt2d3ZjbjVpcWZvb29wbXl6dmI0cXpiYSIsImF1ZCI6ImRpZDp3ZWI6ZmVlZC5hdHByb3RvLmJsdWUiLCJleHAiOjIwMDAwMDAwMDB9.50SlT6vw26HsDXVDM4D2D53_Dvzd6bjp3TDc5EyDVD4ob9i3EEB7fmaKE0XR4egMS9Kf9eMdVqH5gJNCaIah4Q'  # noqa: E501
_TEST_SIGNING_KEY = 'did:key:zQ3shc6V2kvUxn7hNmPy9JMToKT7u2NH27SnKNxGL1GcBcS4j'


if t.TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


def _always_valid(*_: object) -> bool:
    return True


def test_parse_jwt_empty() -> None:
    with pytest.raises(TokenDecodeError):
        parse_jwt('')


def test_parse_jwt() -> None:
    payload, signing_input, header, signature = parse_jwt(_TEST_JWT_EXPIRED)

    assert header['typ'] == 'JWT'
    assert header['alg'] == 'ES256K'

    assert payload
    assert signing_input
    assert len(signature) == 64


def test_get_jwt_payload() -> None:
    payload = get_jwt_payload(_TEST_JWT_EXPIRED)
    assert payload.iss == 'did:plc:kvwvcn5iqfooopmyzvb4qzba'
    assert payload.aud == 'did:web:feed.atproto.blue'
    assert payload.exp == 1704841138


def test_validate_jwt_payload_expired() -> None:
    payload = get_jwt_payload(_TEST_JWT_EXPIRED)
    with pytest.raises(TokenExpiredSignatureError):
        validate_jwt_payload(payload)


def test_validate_jwt_payload_valid() -> None:
    payload = get_jwt_payload(_TEST_JWT_INVALID_SIGN)
    validate_jwt_payload(payload)


def test_verify_jwt_valid_signature(monkeypatch: 'MonkeyPatch') -> None:
    def get_signing_key(_: str, __: bool) -> str:
        return _TEST_SIGNING_KEY

    # allow expired token
    monkeypatch.setattr('atproto_server.auth.jwt._validate_exp', _always_valid)

    verify_jwt(_TEST_JWT_EXPIRED, get_signing_key, own_did=None, lxm=None)


_SERVICE = f'{AUD}#svc'
_OTHER_LXM = 'app.bsky.feed.describeFeedGenerator'


_P256 = Signer(P256())
_P256_ROTATED = Signer(P256())
_K256 = Signer(Secp256k1())
_K256_ROTATED = Signer(Secp256k1())

_SIGNERS = pytest.mark.parametrize('signer', [_P256, _K256], ids=['p256', 'k256'])


class _KeyResolver:
    """Returns the cached key, or the fresh one when asked to bypass the cache."""

    def __init__(self, cached: str, fresh: t.Optional[str] = None) -> None:
        self._cached = cached
        self._fresh = cached if fresh is None else fresh
        self.calls: t.List[t.Tuple[str, bool]] = []

    def resolve(self, iss: str, force_refresh: bool) -> str:
        self.calls.append((iss, force_refresh))
        return self._fresh if force_refresh else self._cached

    async def resolve_async(self, iss: str, force_refresh: bool) -> str:
        return self.resolve(iss, force_refresh)


class _Verify(t.Protocol):
    def __call__(self, jwt: str, resolver: _KeyResolver, **kwargs: t.Any) -> JwtPayload: ...


def _verify_sync(jwt: str, resolver: _KeyResolver, **kwargs: t.Any) -> JwtPayload:
    return verify_jwt(jwt, resolver.resolve, **kwargs)


def _verify_async(jwt: str, resolver: _KeyResolver, **kwargs: t.Any) -> JwtPayload:
    async def verify() -> JwtPayload:
        return await verify_jwt_async(jwt, resolver.resolve_async, **kwargs)

    return asyncio.run(verify())


@pytest.fixture(params=[_verify_sync, _verify_async], ids=['sync', 'async'])
def verify(request: pytest.FixtureRequest) -> _Verify:
    function: _Verify = request.param
    return function


def _assert_rejected(verify: _Verify, jwt: str, error: t.Type[InvalidTokenError], **kwargs: t.Any) -> None:
    """Check that a token is rejected before the key of its issuer is resolved."""
    resolver = _KeyResolver(_K256.did_key)

    with pytest.raises(InvalidTokenError) as exc_info:
        verify(jwt, resolver, **{'own_did': AUD, 'lxm': LXM, **kwargs})

    assert type(exc_info.value) is error
    assert resolver.calls == []


@_SIGNERS
def test_verify_jwt_accepts_valid_token(verify: _Verify, signer: Signer) -> None:
    resolver = _KeyResolver(signer.did_key)

    payload = verify(build_jwt(signer), resolver, own_did=AUD, lxm=LXM, max_age=300)

    assert payload.iss == ISS
    assert payload.aud == AUD
    assert payload.lxm == LXM
    assert resolver.calls == [(ISS, False)]


def test_verify_jwt_rejects_token_without_exp(verify: _Verify) -> None:
    _assert_rejected(verify, build_jwt(_K256, exp=None), TokenMissingExpirationError)


@pytest.mark.parametrize(
    'typ', ['at+jwt', 'refresh+jwt', 'dpop+jwt', 'AT+JWT', 'application/at+jwt', 'Application/DPoP+JWT']
)
def test_verify_jwt_rejects_forbidden_typ(verify: _Verify, typ: str) -> None:
    _assert_rejected(verify, build_jwt(_K256, header={'typ': typ}), TokenInvalidTypeError)


@pytest.mark.parametrize('typ', [None, 'JWT', 'jwt'])
def test_verify_jwt_accepts_other_typ(verify: _Verify, typ: t.Optional[str]) -> None:
    verify(build_jwt(_K256, header={'typ': typ}), _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM)


@pytest.mark.parametrize('typ', [1, True, ['at+jwt'], {}])
def test_verify_jwt_rejects_non_string_typ(verify: _Verify, typ: t.Any) -> None:
    _assert_rejected(verify, build_jwt(_K256, header={'typ': typ}), TokenDecodeError)


@pytest.mark.parametrize('crit', [['exp'], ['b64'], [], '', False])
def test_verify_jwt_rejects_critical_extensions(verify: _Verify, crit: t.Any) -> None:
    _assert_rejected(verify, build_jwt(_K256, header={'crit': crit, 'b64': True}), TokenDecodeError)


@pytest.mark.parametrize('name', ['typ', 'crit'])
def test_verify_jwt_rejects_null_in_header(verify: _Verify, name: str) -> None:
    header = encode_json({'alg': 'ES256K', name: None})
    _assert_rejected(verify, join_segments(header, encode_json({'iss': ISS})), TokenDecodeError)


@pytest.mark.parametrize('alg', [None, 'none', 'None', '', 'HS256', 'RS256', 'es256k', 1, ['ES256K'], {}])
def test_verify_jwt_rejects_missing_or_unsupported_alg(verify: _Verify, alg: t.Any) -> None:
    _assert_rejected(verify, build_jwt(_K256, header={'alg': alg}), TokenInvalidAlgorithmError)


@_SIGNERS
def test_verify_jwt_rejects_alg_of_another_key_type(verify: _Verify, signer: Signer) -> None:
    wrong_alg = _P256.alg if signer is _K256 else _K256.alg
    jwt = build_jwt(signer, header={'alg': wrong_alg})

    with pytest.raises(TokenInvalidAlgorithmError, match=f'Expected {signer.alg}$'):
        verify(jwt, _KeyResolver(signer.did_key), own_did=AUD, lxm=LXM)


@pytest.mark.parametrize(
    ('own_did', 'aud'),
    [
        (AUD, AUD),
        (_SERVICE, _SERVICE),
        ([AUD, _SERVICE], AUD),
        ([AUD, _SERVICE], _SERVICE),
        ((AUD, _SERVICE), _SERVICE),
        ({AUD, _SERVICE}, _SERVICE),
        (AUD, [AUD]),
        (AUD, ['did:web:other.example.com', AUD]),
        ([AUD, _SERVICE], ['did:web:other.example.com', _SERVICE]),
        (None, 'did:web:other.example.com'),
        (None, None),
    ],
)
def test_verify_jwt_accepts_audience(verify: _Verify, own_did: t.Any, aud: t.Any) -> None:
    verify(build_jwt(_K256, aud=aud), _KeyResolver(_K256.did_key), own_did=own_did, lxm=LXM)


@pytest.mark.parametrize(
    ('own_did', 'aud'),
    [
        (AUD, 'did:web:other.example.com'),
        (AUD, _SERVICE),
        (_SERVICE, AUD),
        ([AUD], _SERVICE),
        ([_SERVICE, f'{AUD}#other'], AUD),
        (AUD, AUD.upper()),
        (AUD, ''),
        (AUD, []),
        (AUD, [_SERVICE]),
        (AUD, None),
    ],
)
def test_verify_jwt_rejects_audience(verify: _Verify, own_did: t.Any, aud: t.Any) -> None:
    _assert_rejected(verify, build_jwt(_K256, aud=aud), TokenInvalidAudienceError, own_did=own_did)


@pytest.mark.parametrize('lxm', [None, '', _OTHER_LXM, LXM.lower()])
def test_verify_jwt_rejects_lxm(verify: _Verify, lxm: t.Optional[str]) -> None:
    _assert_rejected(verify, build_jwt(_K256, lxm=lxm), TokenInvalidMethodError)


@pytest.mark.parametrize('lxm', [None, _OTHER_LXM])
def test_verify_jwt_skips_lxm_check(verify: _Verify, lxm: t.Optional[str]) -> None:
    payload = verify(build_jwt(_K256, lxm=lxm), _KeyResolver(_K256.did_key), own_did=AUD, lxm=None)
    assert payload.lxm == lxm


@pytest.mark.parametrize('kwargs', [{'own_did': ''}, {'own_did': []}, {'own_did': [AUD, '']}, {'lxm': ''}])
def test_verify_jwt_refuses_empty_requirements(verify: _Verify, kwargs: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValueError, match='must not be empty'):
        verify(build_jwt(_K256), _KeyResolver(_K256.did_key), **{'own_did': AUD, 'lxm': LXM, **kwargs})


def test_verify_jwt_does_not_limit_lifetime_by_default(verify: _Verify) -> None:
    ten_years = 10 * 365 * 24 * 3600
    jwt = build_jwt(_K256, exp=int(time.time()) + ten_years)

    verify(jwt, _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM)
    _assert_rejected(verify, jwt, TokenLifetimeTooLongError, max_age=300)


@pytest.mark.parametrize('iat_offset', [None, 0, -200])
def test_verify_jwt_accepts_token_within_max_age(verify: _Verify, iat_offset: t.Optional[int]) -> None:
    now = int(time.time())
    iat = None if iat_offset is None else now + iat_offset

    verify(build_jwt(_K256, iat=iat, exp=now + 200), _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM, max_age=300)


@pytest.mark.parametrize(('iat_offset', 'exp_offset'), [(0, 400), (None, 400), (-400, 60)])
def test_verify_jwt_applies_leeway_to_max_age(verify: _Verify, iat_offset: t.Optional[int], exp_offset: int) -> None:
    now = int(time.time())
    iat = None if iat_offset is None else now + iat_offset
    jwt = build_jwt(_K256, iat=iat, exp=now + exp_offset)

    _assert_rejected(verify, jwt, TokenLifetimeTooLongError, max_age=300)
    verify(jwt, _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM, max_age=300, leeway=200)


@pytest.mark.parametrize(
    ('claim', 'offset', 'error'),
    [
        ('exp', -100, TokenExpiredSignatureError),
        ('iat', 100, TokenImmatureSignatureError),
        ('nbf', 100, TokenImmatureSignatureError),
    ],
)
def test_verify_jwt_checks_time_claims(
    verify: _Verify, claim: str, offset: int, error: t.Type[InvalidTokenError]
) -> None:
    claims: t.Dict[str, t.Any] = {claim: int(time.time()) + offset}
    jwt = build_jwt(_K256, **claims)

    _assert_rejected(verify, jwt, error)
    verify(jwt, _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM, leeway=200)


_FROZEN_NOW = 1_800_000_000


@pytest.mark.parametrize('leeway', [0, 5])
@pytest.mark.parametrize(
    ('claim', 'accepted', 'rejected', 'error'),
    [
        ('exp', 1, 0, TokenExpiredSignatureError),
        ('iat', 0, 1, TokenImmatureSignatureError),
        ('nbf', 0, 1, TokenImmatureSignatureError),
        ('exp', 300, 301, TokenLifetimeTooLongError),
        ('iat', -300, -301, TokenLifetimeTooLongError),
    ],
    ids=['exp', 'iat', 'nbf', 'exp-max-age', 'iat-max-age'],
)
def test_verify_jwt_time_boundaries(
    verify: _Verify,
    monkeypatch: pytest.MonkeyPatch,
    leeway: int,
    claim: str,
    accepted: int,
    rejected: int,
    error: t.Type[InvalidTokenError],
) -> None:
    monkeypatch.setattr('atproto_server.auth.jwt._get_now', lambda: float(_FROZEN_NOW))
    shift = leeway if rejected > accepted else -leeway

    def build(offset: int) -> str:
        claims: t.Dict[str, t.Any] = {'iat': _FROZEN_NOW, 'exp': _FROZEN_NOW + 60, claim: _FROZEN_NOW + offset + shift}
        return build_jwt(_K256, **claims)

    verify(build(accepted), _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM, max_age=300, leeway=leeway)
    _assert_rejected(verify, build(rejected), error, max_age=300, leeway=leeway)


def test_verify_jwt_accepts_past_nbf(verify: _Verify) -> None:
    verify(build_jwt(_K256, nbf=int(time.time()) - 10), _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM)


@pytest.mark.parametrize(
    'iss',
    [
        None,
        '',
        'https://example.com',
        'did:plc',
        ISS + chr(10),
        f'{ISS}#',
        f'{ISS}#a#b',
        '#atproto_labeler',
        f'{ISS}#a/b',
        f'{ISS}#a b',
        f'{ISS}#a' + chr(10),
        f'{ISS}#é',
    ],
)
def test_verify_jwt_rejects_issuer(verify: _Verify, iss: t.Optional[str]) -> None:
    _assert_rejected(verify, build_jwt(_K256, iss=iss), TokenInvalidIssuerError)


def test_verify_jwt_passes_issuer_service_to_callback(verify: _Verify) -> None:
    iss = f'{ISS}#atproto_labeler'
    resolver = _KeyResolver(_K256.did_key)

    assert verify(build_jwt(_K256, iss=iss), resolver, own_did=AUD, lxm=LXM).iss == iss
    assert resolver.calls == [(iss, False)]


@pytest.mark.parametrize(
    ('cached', 'fresh'),
    [(_P256, _P256_ROTATED), (_K256, _K256_ROTATED), (_P256, _K256), (_K256, _P256)],
    ids=['p256', 'k256', 'p256-to-k256', 'k256-to-p256'],
)
def test_verify_jwt_refetches_rotated_key(verify: _Verify, cached: Signer, fresh: Signer) -> None:
    resolver = _KeyResolver(cached.did_key, fresh.did_key)

    verify(build_jwt(fresh), resolver, own_did=AUD, lxm=LXM)

    assert resolver.calls == [(ISS, False), (ISS, True)]


def test_verify_jwt_refetches_malformed_key(verify: _Verify) -> None:
    verify(build_jwt(_K256), _KeyResolver('malformed', _K256.did_key), own_did=AUD, lxm=LXM)


@pytest.mark.parametrize(
    ('cached', 'fresh', 'error'),
    [
        (_K256_ROTATED.did_key, None, TokenInvalidSignatureError),
        (_K256_ROTATED.did_key, _P256.did_key, TokenInvalidAlgorithmError),
        (_P256.did_key, None, TokenInvalidAlgorithmError),
        (_P256.did_key, _K256_ROTATED.did_key, TokenInvalidSignatureError),
        ('malformed', None, TokenInvalidSignatureError),
        ('did:key:zmalformed', None, TokenInvalidSignatureError),
        (_K256.did_key.replace('did:key:', ''), None, TokenInvalidSignatureError),
        (_K256_ROTATED.did_key, 'malformed', TokenInvalidSignatureError),
    ],
    ids=[
        'other-key',
        'other-key-to-other-type',
        'other-type',
        'other-type-to-other-key',
        'malformed',
        'malformed-multibase',
        'no-did-key-prefix',
        'other-key-to-malformed',
    ],
)
def test_verify_jwt_rejects_signature(
    verify: _Verify, cached: str, fresh: t.Optional[str], error: t.Type[InvalidTokenError]
) -> None:
    resolver = _KeyResolver(cached, fresh)

    with pytest.raises(TokenInvalidSignatureError) as exc_info:
        verify(build_jwt(_K256), resolver, own_did=AUD, lxm=LXM)

    assert type(exc_info.value) is error
    assert resolver.calls == [(ISS, False), (ISS, True)]


def test_verify_jwt_propagates_callback_error(verify: _Verify) -> None:
    class BrokenResolver(_KeyResolver):
        @te.override
        def resolve(self, iss: str, force_refresh: bool) -> str:
            raise ConnectionError('offline')

    with pytest.raises(ConnectionError, match='offline'):
        verify(build_jwt(_K256), BrokenResolver(_K256.did_key), own_did=AUD, lxm=LXM)


@pytest.mark.parametrize(
    ('kwargs', 'omitted'),
    [
        ({}, ['own_did', 'lxm']),
        ({'own_did': _SERVICE}, ['lxm']),
        ({'own_did': None}, ['lxm']),
        ({'lxm': _OTHER_LXM}, ['own_did']),
        ({'lxm': None}, ['own_did']),
        ({'own_did': None, 'lxm': None}, []),
        ({'own_did': _SERVICE, 'lxm': _OTHER_LXM}, []),
    ],
)
def test_verify_jwt_warns_about_omitted_arguments(
    verify: _Verify, kwargs: t.Dict[str, t.Any], omitted: t.List[str]
) -> None:
    jwt = build_jwt(_K256, aud=_SERVICE, lxm=_OTHER_LXM)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        verify(jwt, _KeyResolver(_K256.did_key), **kwargs)

    assert [warning.category for warning in caught] == [DeprecationWarning] * len(omitted)
    assert [str(warning.message).split('`')[1] for warning in caught] == omitted
    assert all(warning.filename == __file__ for warning in caught)


_HEADER = encode_json({'typ': 'JWT', 'alg': 'ES256K'})
_PAYLOAD = encode_json({'iss': ISS})


_VALID_TOKEN = join_segments(_HEADER, _PAYLOAD)
_MALFORMED_TOKENS = {
    'empty': '',
    'one-dot': '.',
    'two-dots': '..',
    'two-segments': 'a.b',
    'four-segments': _VALID_TOKEN + '.c2ln',
    'non-ascii': _VALID_TOKEN + 'é',
    'surrogate': _VALID_TOKEN + chr(0xD800),
    'newline': _VALID_TOKEN + chr(10),
    'header-alphabet': join_segments(_HEADER + b'!', _PAYLOAD),
    'payload-alphabet': join_segments(_HEADER, b'a+/b'),
    'payload-length': join_segments(_HEADER, b'abcde'),
    'signature-length': join_segments(_HEADER, _PAYLOAD, b'abcde'),
    'signature-padding': join_segments(_HEADER, _PAYLOAD, b'===='),
    'header-not-json': join_segments(base64url_encode(b'not json'), _PAYLOAD),
    'header-not-utf8': join_segments(base64url_encode(bytes([0x22, 0xFF, 0x22])), _PAYLOAD),
    'header-too-deep': join_segments(base64url_encode(b'[' * 10_000), _PAYLOAD),
    'header-nan': join_segments(base64url_encode(b'{"alg":NaN}'), _PAYLOAD),
    'header-list': join_segments(encode_json(['alg']), _PAYLOAD),
    'header-string': join_segments(encode_json('alg'), _PAYLOAD),
    'header-number': join_segments(encode_json(1), _PAYLOAD),
    'header-boolean': join_segments(encode_json(True), _PAYLOAD),
    'header-null': join_segments(encode_json(None), _PAYLOAD),
}


@pytest.mark.parametrize('jwt', _MALFORMED_TOKENS.values(), ids=_MALFORMED_TOKENS.keys())
def test_parse_jwt_rejects_malformed_token(jwt: str) -> None:
    with pytest.raises(TokenDecodeError):
        parse_jwt(jwt)

    with pytest.raises(TokenDecodeError):
        get_jwt_payload(jwt)


def test_parse_jwt_accepts_bytes_and_padding() -> None:
    payload = base64url_encode(b'{"a":1}') + b'='
    assert parse_jwt(join_segments(_HEADER, payload).encode('ASCII'))[0] == b'{"a":1}'


@pytest.mark.parametrize(
    'payload',
    [
        b'',
        b'not json',
        bytes([0x7B, 0xFF, 0x7D]),
        b'[]',
        b'"iss"',
        b'1',
        b'null',
        pytest.param(b'[' * 10_000, id='too-deep'),
        b'{"iss":1}',
        b'{"iss":["did:plc:a"]}',
        b'{"aud":1}',
        b'{"aud":["did:plc:a",1]}',
        b'{"aud":{}}',
        b'{"lxm":1}',
        b'{"lxm":["app.bsky.feed.getFeedSkeleton"]}',
        *(
            b'{"%s":%s}' % (claim, value)
            for claim in (b'exp', b'iat', b'nbf')
            for value in (b'1.5', b'1.0', b'NaN', b'Infinity', b'1e400', b'true', b'"1"', b'[]')
        ),
        pytest.param(b'{"exp":%s}' % (b'9' * 5_000), id='exp-too-long'),
    ],
)
def test_decode_jwt_payload_rejects_malformed_payload(payload: bytes) -> None:
    with pytest.raises(TokenDecodeError):
        decode_jwt_payload(payload)


@pytest.mark.parametrize(
    ('payload', 'message'),
    [
        (b'{"iss":["secret"]}', 'Invalid claim iss: Input should be a valid string'),
        (b'{"exp":"secret"}', 'Invalid claim exp: Input should be a valid integer'),
        (b'{"aud":{"secret":1}}', 'Invalid claim aud: Input should be a valid string'),
    ],
)
def test_decode_jwt_payload_error_has_no_values(payload: bytes, message: str) -> None:
    with pytest.raises(TokenDecodeError) as exc_info:
        decode_jwt_payload(payload)

    assert str(exc_info.value) == message


@pytest.mark.parametrize('header', [{'alg': 'x' * 10_000}, {'alg': ['x' * 10_000]}], ids=['string', 'list'])
def test_verify_jwt_error_shortens_alg(verify: _Verify, header: t.Dict[str, t.Any]) -> None:
    resolver = _KeyResolver(_K256.did_key)

    with pytest.raises(InvalidTokenError) as exc_info:
        verify(build_jwt(_K256, header=header), resolver, own_did=AUD, lxm=LXM)

    assert len(str(exc_info.value)) < 200


def test_verify_jwt_handles_huge_integers(verify: _Verify) -> None:
    huge = 10**400

    verify(build_jwt(_K256, exp=huge), _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM)
    verify(build_jwt(_K256, iat=-huge), _KeyResolver(_K256.did_key), own_did=AUD, lxm=LXM)

    _assert_rejected(verify, build_jwt(_K256, exp=huge), TokenLifetimeTooLongError, max_age=300)
    _assert_rejected(verify, build_jwt(_K256, exp=-huge), TokenExpiredSignatureError)
    _assert_rejected(verify, build_jwt(_K256, iat=huge), TokenImmatureSignatureError)
    _assert_rejected(verify, build_jwt(_K256, nbf=huge), TokenImmatureSignatureError)


def test_decode_jwt_payload_keeps_unknown_claims() -> None:
    payload = decode_jwt_payload(b'{"iss":"did:plc:a","custom":{"a":1}}')
    assert payload.model_extra == {'custom': {'a': 1}}


def test_validate_jwt_payload_checks_nbf() -> None:
    payload = JwtPayload(nbf=int(time.time()) + 100)

    with pytest.raises(TokenImmatureSignatureError):
        validate_jwt_payload(payload)

    validate_jwt_payload(payload, leeway=200)
