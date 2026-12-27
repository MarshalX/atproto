import json

import pytest
from atproto_crypto import did as did_module
from atproto_crypto.consts import P256_JWT_ALG, SECP256K1_JWT_ALG
from atproto_crypto.did import (
    Multikey,
    format_did_key,
    format_multikey,
    get_did_key,
    get_multikey_alg,
    parse_did_key,
    private_key_to_did_key,
)
from atproto_crypto.exceptions import (
    DidKeyError,
    IncorrectMultikeyPrefixError,
    MalformedPublicKeyError,
    UnsupportedKeyTypeError,
)
from cryptography.hazmat.primitives.asymmetric import ec

from tests.interop_test_files import CRYPTO_TEST_FILES_DIR

_each_multikey = pytest.mark.parametrize(
    ('multikey', 'jwt_alg'),
    [
        ('zDnaembgSGUhZULN2Caob4HLJPaxBh92N7rtH21TErzqf8HQo', P256_JWT_ALG),
        ('zQ3shc6V2kvUxn7hNmPy9JMToKT7u2NH27SnKNxGL1GcBcS4j', SECP256K1_JWT_ALG),
    ],
    ids=['p256', 'secp256k1'],
)


@_each_multikey
def test_get_multikey_alg(multikey: str, jwt_alg: str) -> None:
    assert get_multikey_alg(multikey) == jwt_alg


def test_get_multikey_alg_unsupported_key_type() -> None:
    with pytest.raises(UnsupportedKeyTypeError):
        get_multikey_alg('zxdM8dSstjrpZaRUwBmDvjGXweKuEMVN95A9oJBFjkWMh')


def test_get_multikey_alg_wrong_multibase() -> None:
    with pytest.raises(IncorrectMultikeyPrefixError):
        get_multikey_alg('uVGhlIEFUIFByb3RvY29sIFNESyBmb3IgUHl0aG9uIGJ5IE1hcnNoYWw')


@_each_multikey
def test_multikey_compress_decompress(multikey: str, jwt_alg: str) -> None:
    parsed = Multikey.from_str(multikey)

    assert parsed.jwt_alg == jwt_alg
    assert parsed.to_str() == multikey
    assert format_multikey(parsed.jwt_alg, parsed.key_bytes) == multikey


def test_parse_multikey_unsupported_key_type() -> None:
    with pytest.raises(UnsupportedKeyTypeError):
        Multikey.from_str('zxdM8dSstjrpZaRUwBmDvjGXweKuEMVN95A9oJBFjkWMh')


def test_parse_multikey_alg_wrong_multibase() -> None:
    with pytest.raises(IncorrectMultikeyPrefixError):
        Multikey.from_str('uVGhlIEFUIFByb3RvY29sIFNESyBmb3IgUHl0aG9uIGJ5IE1hcnNoYWw')


@pytest.mark.parametrize(
    ('key_type', 'key', 'did_key'),
    [
        (
            'EcdsaSecp256r1VerificationKey2019',
            'zxdM8dSstjrpZaRUwBmDvjGXweKuEMVN95A9oJBFjkWMh',
            'did:key:zDnaembgSGUhZULN2Caob4HLJPaxBh92N7rtH21TErzqf8HQo',
        ),
        (
            'EcdsaSecp256k1VerificationKey2019',
            'zQYEBzXeuTM9UR3rfvNag6L3RNAs5pQZyYPsomTsgQhsxLdEgCrPTLgFna8yqCnxPpNT7DBk6Ym3dgPKNu86vt9GR',
            'did:key:zQ3shXjHeiBuRCKmM36cuYnm7YEMzhGnCmCyW92sRJ9pribSF',
        ),
        (
            'Multikey',
            'zQ3shXjHeiBuRCKmM36cuYnm7YEMzhGnCmCyW92sRJ9pribSF',
            'did:key:zQ3shXjHeiBuRCKmM36cuYnm7YEMzhGnCmCyW92sRJ9pribSF',
        ),
    ],
    ids=['p256', 'secp256k1', 'multikey'],
)
def test_get_did_key(key_type: str, key: str, did_key: str) -> None:
    assert get_did_key(key_type, key) == did_key


@pytest.mark.parametrize('key_type', ['EcdsaSecp256r1VerificationKey2019', 'EcdsaSecp256k1VerificationKey2019'])
@pytest.mark.parametrize('key', ['', 'z', '!', 'z0OIl', 'zzz', 'f04' + 'ff' * 64])
def test_get_did_key_malformed_key(key_type: str, key: str) -> None:
    with pytest.raises(MalformedPublicKeyError):
        get_did_key(key_type, key)


def _fail_to_decode(data: str) -> bytes:
    pytest.fail('decoded')


@pytest.mark.parametrize('key_type', ['EcdsaSecp256r1VerificationKey2019', 'Multikey'])
def test_get_did_key_does_not_decode_oversized_key(monkeypatch: pytest.MonkeyPatch, key_type: str) -> None:
    monkeypatch.setattr(did_module, 'multibase_to_bytes', _fail_to_decode)

    with pytest.raises(MalformedPublicKeyError):
        get_did_key(key_type, 'z' + '2' * 1024)


def test_malformed_key_error_is_did_key_error_and_value_error() -> None:
    assert issubclass(MalformedPublicKeyError, DidKeyError)
    assert issubclass(MalformedPublicKeyError, ValueError)


def test_format_did_key_unsupported_key_type() -> None:
    with pytest.raises(UnsupportedKeyTypeError):
        format_did_key('blabla', b'')


@pytest.mark.parametrize(
    ('curve', 'jwt_alg', 'public_key_of_3'),
    [
        (
            ec.SECP256R1(),
            P256_JWT_ALG,
            (
                '045ecbe4d1a6330a44c8f7ef951d4bf165e6c6b721efada985fb41661bc6e7fd6c'
                '8734640c4998ff7e374b06ce1a64a2ecd82ab036384fb83d9a79b127a27d5032'
            ),
        ),
        (
            ec.SECP256K1(),
            SECP256K1_JWT_ALG,
            (
                '04f9308a019258c31049344f85f89d5229b531c845836f99b08601f113bce036f9'
                '388f7b0f632de8140fe337e62a37f3566500a99934c2231b6cb9fd7584b8e672'
            ),
        ),
    ],
    ids=['p256', 'secp256k1'],
)
def test_private_key_to_did_key(curve: ec.EllipticCurve, jwt_alg: str, public_key_of_3: str) -> None:
    key_bytes = bytes.fromhex(public_key_of_3)

    did_key = private_key_to_did_key(ec.derive_private_key(3, curve))
    assert did_key == format_did_key(jwt_alg, key_bytes)

    multikey = parse_did_key(did_key)
    assert multikey.jwt_alg == jwt_alg
    assert multikey.key_bytes == key_bytes


def test_private_key_to_did_key_unsupported_key_type() -> None:
    with pytest.raises(UnsupportedKeyTypeError):
        private_key_to_did_key(ec.generate_private_key(ec.SECP384R1()))


@pytest.mark.parametrize(('name', 'jwt_alg'), [('K256', SECP256K1_JWT_ALG), ('P256', P256_JWT_ALG)])
def test_interop_did_keys(name: str, jwt_alg: str) -> None:
    for case in json.loads(CRYPTO_TEST_FILES_DIR.joinpath(f'w3c_didkey_{name}.json').read_text(encoding='UTF-8')):
        multikey = parse_did_key(case['publicDidKey'])

        assert multikey.jwt_alg == jwt_alg
        assert format_did_key(jwt_alg, multikey.key_bytes) == case['publicDidKey']
