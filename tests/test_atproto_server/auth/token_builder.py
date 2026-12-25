"""Builds signed service auth tokens, valid or not."""

import json
import time
import typing as t

from atproto_crypto.algs import P256, Secp256k1
from atproto_crypto.did import private_key_to_did_key
from atproto_server.auth.utils import base64url_encode
from cryptography.hazmat.primitives.asymmetric import ec

ISS: t.Final = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'
AUD: t.Final = 'did:web:me.example.com'
LXM: t.Final = 'app.bsky.feed.getFeedSkeleton'


class Signer:
    def __init__(self, alg: t.Union[P256, Secp256k1]) -> None:
        self._algorithm = alg
        self._private_key = ec.generate_private_key(alg.curve)
        self.alg = alg.NAME
        self.did_key = private_key_to_did_key(self._private_key)

    def sign(self, signing_input: bytes) -> bytes:
        return self._algorithm.sign(self._private_key, signing_input)


def encode_json(value: t.Any) -> bytes:
    return base64url_encode(json.dumps(value).encode('UTF-8'))


def join_segments(header: bytes, payload: bytes, signature: bytes = b'c2ln') -> str:
    return b'.'.join((header, payload, signature)).decode('ASCII')


def _without_none(values: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    return {key: value for key, value in values.items() if value is not None}


def build_jwt(signer: Signer, header: t.Optional[t.Dict[str, t.Any]] = None, **claims: t.Any) -> str:
    """Build a signed token that is valid by default. A header field or a claim set to ``None`` is left out."""
    now = int(time.time())
    header = _without_none({'typ': 'JWT', 'alg': signer.alg, **(header or {})})
    payload = _without_none({'iss': ISS, 'aud': AUD, 'lxm': LXM, 'iat': now, 'exp': now + 60, **claims})

    header_segment, payload_segment = encode_json(header), encode_json(payload)
    signature = signer.sign(header_segment + b'.' + payload_segment)

    return join_segments(header_segment, payload_segment, base64url_encode(signature))
