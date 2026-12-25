---
description: "Authentication of requests to a Python XRPC server: service tokens, bearer tokens, admin passwords, OAuth login for websites, and verifiers of your own."
---

# Authentication

Pass an object of these classes as `auth=` to a method, or as `prefix_auth=` to a router or a server. The credentials that it returns are in `ctx.auth`. Examples are in [Building a server](../guides/server.md#authentication).

## Service tokens

The PDS of a user signs a short-lived token for each call that it passes to your service, and services sign them for each other.

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: ServiceAuth
   :members:
   :show-inheritance:

.. autoclass:: AsyncServiceAuth
   :members:
   :show-inheritance:

.. autoclass:: ServiceCredentials
   :members:
   :show-inheritance:
```

### Tokens that were used

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: ReplayStore
   :members:
   :show-inheritance:

.. autoclass:: AsyncReplayStore
   :members:
   :show-inheritance:

.. autoclass:: MemoryReplayStore
   :members:
   :show-inheritance:

.. autoclass:: AsyncMemoryReplayStore
   :members:
   :show-inheritance:
```

### Calling other services

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: ServiceSession
   :members:
   :show-inheritance:

.. autofunction:: create_service_jwt
```

## Bearer tokens

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: BearerAuth
   :members:
   :show-inheritance:

.. autoclass:: AsyncBearerAuth
   :members:
   :show-inheritance:
```

## Administrator password

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: AdminAuth
   :members:
   :show-inheritance:

.. autoclass:: AsyncAdminAuth
   :members:
   :show-inheritance:

.. autoclass:: AdminCredentials
   :members:
   :show-inheritance:
```

## Login with OAuth

For web applications whose users log in with their account of the AT Protocol. See [OAuth](../guides/oauth.md).

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: OAuthWebFlow
   :members:
   :show-inheritance:

.. autoclass:: AsyncOAuthWebFlow
   :members:
   :show-inheritance:

.. autoclass:: SignedCookie
   :members:
   :show-inheritance:

.. autoclass:: LoginFailure
   :members:
   :show-inheritance:
```

## Your own kind

```{eval-rst}
.. currentmodule:: atproto_server.auth

.. autoclass:: Auth
   :members:
   :show-inheritance:

.. autoclass:: AsyncAuth
   :members:
   :show-inheritance:

.. autofunction:: any_of

.. autodata:: NO_AUTH
   :no-value:
```

## Verifying a token yourself

[verify_jwt](#atproto_server.auth.jwt.verify_jwt) does the whole check: decode, validate the time claims, check the audience and the method, resolve the issuer's signing key and verify the signature. You supply the key lookup, because that is a network call the SDK will not make behind your back:

```python
from atproto import IdResolver, verify_jwt

resolver = IdResolver()


def get_signing_key(did: str, force_refresh: bool) -> str:
    return resolver.did.resolve_atproto_key(did, force_refresh)


payload = verify_jwt(
    jwt,
    get_signing_key,
    own_did='did:web:feed.example.com',
    lxm='app.bsky.feed.getFeedSkeleton',
)
print(payload.iss)  # the DID that signed the request
```

[verify_jwt_async](#atproto_server.auth.jwt.verify_jwt_async) is the same with an awaited callback. Pair it with `AsyncIdResolver`. Give the resolver a cache; [Resolving identities](../guides/identity.md) covers that.

The callback is called with `force_refresh=False` first. If the signature does not verify, it is called again with `force_refresh=True` and the signature is re-checked against the fresh key. That is what makes verification survive a key rotation: a token signed with the new key still verifies even though your cache holds the old one. If the fresh key is identical to the cached one, no second attempt is made and `TokenInvalidSignatureError` is raised.

:::{attention}
Pass `own_did` and `lxm`. Without `own_did`, a token the same account genuinely issued for a different service verifies against yours. Without `lxm`, a token issued for one method opens every other one. Omitting either is deprecated and will become an error in the next release; pass `None` to skip a check on purpose.
:::

The audience is compared exactly, so `did:web:feed.example.com` and `did:web:feed.example.com#bsky_fg` are two audiences. Pass a list to accept both: a PDS names only the DID today.

A token without `exp` is always rejected, and so are OAuth access tokens, refresh tokens and DPoP proofs. `max_age` also limits how far ahead `exp` and how far back `iat` may be, in seconds; service tokens are short-lived, so five minutes is a good limit.

`leeway` widens the `exp`, `iat` and `nbf` windows by that many seconds, for clock skew between you and the issuer.

### The pieces underneath

[parse_jwt](#atproto_server.auth.jwt.parse_jwt)
: Splits the token into payload bytes, signing input, header and signature, base64url-decoding each. No validation beyond structure.

[get_jwt_payload](#atproto_server.auth.jwt.get_jwt_payload)
: Parses and decodes the payload into a [JwtPayload](#atproto_server.auth.jwt.JwtPayload) with `iss`, `sub`, `aud`, `exp`, `iat`, `lxm`, `scope` and anything else the token carries. It does **not** verify the signature. Use it to read a token you already trust, never to decide whether to trust one.

[validate_jwt_payload](#atproto_server.auth.jwt.validate_jwt_payload)
: Checks `exp`, `iat` and `nbf` against the current time. Claims that are absent are not checked.

[decode_jwt_payload](#atproto_server.auth.jwt.decode_jwt_payload)
: Turns already-decoded payload bytes into a `JwtPayload`.

`verify_jwt` calls all of them in order, so you rarely need them individually. Reading `exp` off your own session token is the usual reason to.

### Exceptions

Everything is raised from `atproto_server.exceptions` and inherits `AtProtocolError`:

| Exception                     | Raised when                                                     |
| ----------------------------- | --------------------------------------------------------------- |
| `InvalidTokenError`           | base of everything below it                                     |
| `TokenDecodeError`            | the token is malformed                                          |
| `TokenInvalidIssuerError`     | `iss` is missing or is not a DID                                |
| `TokenInvalidSignatureError`  | the signature did not verify, even against a fresh key          |
| `TokenInvalidAlgorithmError`  | `alg` is missing, unsupported or does not match the signing key |
| `TokenInvalidTypeError`       | `typ` says it is an OAuth token or a DPoP proof                 |
| `TokenInvalidAudienceError`   | `aud` is not one of `own_did`                                   |
| `TokenInvalidMethodError`     | `lxm` is missing or names another method                        |
| `TokenMissingExpirationError` | `exp` is missing                                                |
| `TokenExpiredSignatureError`  | `exp` is in the past                                            |
| `TokenLifetimeTooLongError`   | the token exceeds `max_age`                                     |
| `TokenImmatureSignatureError` | `iat` or `nbf` is in the future                                 |

`TokenInvalidIssuerError` and `TokenInvalidSignatureError` are subclasses of `TokenDecodeError`, and `TokenInvalidAlgorithmError` is a subclass of `TokenInvalidSignatureError`; the rest inherit `InvalidTokenError` directly. Catching `InvalidTokenError` covers every reason the token itself can be rejected.

Errors of your key lookup are passed through as they are. The lookup runs before the signature is checked, so anyone can trigger one by naming an unknown issuer. Treat it as a failed authentication too: with `IdResolver`, catch `AtProtocolError`, which covers both.

A worked service that verifies inbound tokens is in [Building a feed generator](../guides/feed-generator.md).

### Reference

```{eval-rst}
.. automodule:: atproto_server.auth.jwt
   :members:
   :undoc-members:
```
