---
description: "Reference of AT Protocol cryptography in Python: verification of signatures, did:key with P-256 and secp256k1, multibase, JWK and JWS."
---

# Crypto

Signature verification and key parsing. This package exists so that a service can check that a request really came from the account that claims to have sent it: you resolve the issuer's signing key from its DID document, and verify the signature against it.

You need it directly only when you are handling raw signatures. Verifying an inbound service-auth JWT, the common case, goes through [Authentication](../atproto_server/auth.md), which uses this package underneath. See [Building a feed generator](../guides/feed-generator.md).

## Verifying a signature

[verify_signature](#atproto_crypto.verify.verify_signature) takes the public key as a `did:key` string, the bytes that were signed, and the signature:

```python
from atproto import verify_signature

is_valid = verify_signature(did_key, signing_input, signature)
```

It returns a `bool`. A key whose algorithm is not supported raises `UnsupportedSignatureAlgorithmError`; a malformed `did:key` raises one of the `DidKeyError` subclasses.

## did:key and multikeys

A `did:key` is `did:key:` followed by a multikey: the compressed public key, prefixed with a multicodec identifying its curve, encoded as base58btc multibase. [parse_did_key](#atproto_crypto.did.parse_did_key) unwraps both layers and decompresses the key:

```python
from atproto_crypto.did import parse_did_key

multikey = parse_did_key(did_key)  # 'did:key:zQ3s...' or 'did:key:zDna...'
print(multikey.jwt_alg)  # ES256K or ES256
print(len(multikey.key_bytes))  # 65: the decompressed public key
```

[Multikey](#atproto_crypto.did.Multikey) is that pair, `jwt_alg` and `key_bytes`, with [from_str](#atproto_crypto.did.Multikey.from_str) and [to_str](#atproto_crypto.did.Multikey.to_str) for the multikey form without the `did:key:` prefix.

Going the other way:

[format_did_key](#atproto_crypto.did.format_did_key)
: Compress a public key and format it as `did:key:...`.

[format_multikey](#atproto_crypto.did.format_multikey)
: The same without the `did:key:` prefix.

[format_did_key_multikey](#atproto_crypto.did.format_did_key_multikey)
: Prefix a multikey that is already compressed.

[get_multikey_alg](#atproto_crypto.did.get_multikey_alg)
: Read the algorithm out of a multikey without decompressing the key.

[get_did_key](#atproto_crypto.did.get_did_key)
: Convert a DID document verification method, its `type` and `publicKeyMultibase`, into a `did:key`. This is what [DidDocument.get_did_key](#atproto_core.did_doc.DidDocument.get_did_key) calls, and it accepts the three types the protocol uses: `EcdsaSecp256r1VerificationKey2019`, `EcdsaSecp256k1VerificationKey2019` and `Multikey`. It returns `None` for anything else.

[Multibase](multibase.rst) has the raw base58btc encode and decode, if you need the layer below.

## Supported algorithms

| Curve                          | JWT alg  | Multicodec prefix |
| ------------------------------ | -------- | ----------------- |
| `p256` (NIST P-256, secp256r1) | `ES256`  | `0x8024`          |
| `secp256k1`                    | `ES256K` | `0xe701`          |

Both are ECDSA over SHA-256. Signatures must be in the compact 64-byte form, and only the low-S variant is accepted; a high-S signature over otherwise valid data verifies as `False`, per [the cryptography spec](https://atproto.com/specs/cryptography#ecdsa-signature-malleability).

## Signing and JWKs

P-256 keys can be generated, exchanged as JWKs and used to sign, which is what [OAuth](../guides/oauth.md) needs for DPoP proofs and client authentication:

```python
from atproto_crypto.jwk import generate_p256_jwk, get_public_jwk, load_private_jwk
from atproto_crypto.jws import sign_jwt

jwk = generate_p256_jwk(kid='key-1')  # private JWK; keep it secret
public_jwk = get_public_jwk(jwk)

jwt = sign_jwt({'typ': 'JWT', 'kid': 'key-1'}, {'iss': 'did:web:example.com'}, load_private_jwk(jwk))
```

Signatures are produced in the low-S form, so they verify with [verify_signature](#atproto_crypto.verify.verify_signature). [sign_jwt](#atproto_crypto.jws.sign_jwt) picks `ES256` or `ES256K` from the curve of the key, so it signs with secp256k1 keys too. The JWK helpers support P-256 only.

## Set hash and key agreement

Two more primitives serve [Spaces](../guides/spaces.md), which authenticate a repo with a MAC of its host instead of a signature:

[LtHash](#atproto_crypto.lthash.LtHash)
: A homomorphic hash of a set. Elements are added and removed in any order, and two sets with the same elements have the same [digest](#atproto_crypto.lthash.LtHash.digest). The commit of a repo in a space is the digest of its records.

[encapsulate](#atproto_crypto.kem.encapsulate) and [decapsulate](#atproto_crypto.kem.decapsulate)
: Key agreement over P-256, as HPKE ([RFC 9180](https://www.rfc-editor.org/rfc/rfc9180)) defines it. The sender derives a secret from the public key of the recipient, and the recipient derives the same secret from the key share that the sender passes along.

```python
from atproto_crypto.kem import decapsulate, encapsulate

encapsulation = encapsulate(recipient_did_key, info=b'my-protocol')
shared_secret = decapsulate(recipient_private_key, encapsulation.key_share, info=b'my-protocol')

assert shared_secret == encapsulation.shared_secret
```

```{eval-rst}
.. automodule:: atproto_crypto
   :members:
   :undoc-members:
   :show-inheritance:
```

## Submodules

```{toctree}
:maxdepth: 4

did
jwk
jws
kem
lthash
multibase
verify
```
