"""Random damage to valid input from the network. Nothing but the declared errors may come out, soon and without leaks.

``FUZZ_FACTOR=100`` runs a hundred times more rounds, and ``FUZZ_SEED`` starts from another place.
"""

import functools
import gc
import ipaddress
import json
import os
import random
import string
import time
import tracemalloc
import typing as t
from dataclasses import dataclass

import libipld
import pytest
from atproto_client import models
from atproto_client.exceptions import ModelError
from atproto_client.subscriptions import parse_com_atproto_sync_subscribe_repos_message
from atproto_core.car import CAR
from atproto_core.cbor import decode_dag, decode_dag_multi, encode_dag
from atproto_core.did_doc import DidDocument, is_valid_did_doc
from atproto_core.exceptions import AtProtocolError, DAGCBORDecodingError, InvalidCARFile
from atproto_crypto.algs import P256, Secp256k1
from atproto_crypto.exceptions import MalformedPublicKeyError
from atproto_identity.did.resolvers.base_resolver import BaseResolver
from atproto_repo import CreateRecord, DeleteRecord, RepoWriter, verify_commit, verify_record_proof
from atproto_repo.exceptions import RepoError
from atproto_server import Limits
from atproto_server._validation import parse_body
from atproto_server.auth._cookies import BrowserCookie, SignedCookie
from atproto_server.auth.jwt import verify_jwt
from atproto_server.auth.service import ServiceAuth
from atproto_server.auth.utils import base64url_encode
from atproto_server.client_address import TrustedProxies
from atproto_server.exceptions import AuthRequiredError, InvalidRequestError, InvalidTokenError
from atproto_server.http import Headers, XrpcResponse
from atproto_server.params import ParamsParser
from atproto_subscription.exceptions import SubscriptionError
from atproto_subscription.frames import Frame, MessageFrame

from tests.test_atproto_repo.repo_builder import COLLECTION, DID, PRIVATE_KEY, SIGNING_KEY, commit_event, post
from tests.test_atproto_server import lexicons
from tests.test_atproto_server.auth.token_builder import AUD, ISS, LXM, Signer, build_jwt, encode_json, join_segments
from tests.test_atproto_server.helpers import make_request

if t.TYPE_CHECKING:
    from atproto_core.cid import CID

_FACTOR: t.Final = int(os.environ.get('FUZZ_FACTOR', '1'))
_SEED: t.Final = int(os.environ.get('FUZZ_SEED', '1'))

_MAX_SECONDS: t.Final = 2
_MAX_GROWTH: t.Final = 50_000

_SPECIAL_BYTES: t.Final = (b'\x00', b'\xff', b'\x80', b'\xf6', b'\xa0', b'\xd8\x2a', b'\x9b' + b'\xff' * 8, b'\x1b' * 9)
_SPECIAL_TEXT: t.Final = (*'%&=;,."\'[]{}:/#@ \\\r\n\x00\x7f\u20ac\u0660', '%00', '%ff', '..', '::', '9' * 400)

Generate = t.Callable[[random.Random], t.Any]
Consume = t.Callable[[t.Any], object]


@dataclass(frozen=True)
class _Target:
    """Code that reads untrusted input."""

    name: str
    generate: Generate
    consume: Consume
    errors: t.Tuple[t.Type[Exception], ...] = ()
    rounds: int = 1_000


def _damage(rng: random.Random, data: t.Any, special: t.Sequence[t.Any]) -> t.Any:
    """Change, insert, remove or repeat a few pieces of bytes or of a string."""
    for _ in range(rng.choice((1, 1, 2, 5))):
        start = rng.randrange(len(data) + 1)
        end = start + rng.choice((0, 1, 1, 4, 40))
        piece = rng.choice((data[:0], rng.choice(special), data[start:end] * 2, _pick_slice(rng, data)))
        data = data[:start] + piece + data[end:]

    return data


def _pick_slice(rng: random.Random, data: t.Any) -> t.Any:
    start = rng.randrange(len(data) + 1)
    return data[start : start + rng.randrange(20)]


def _damage_bytes(rng: random.Random, data: bytes) -> bytes:
    if data and rng.random() < 0.3:
        position = rng.randrange(len(data))
        return data[:position] + bytes([rng.randrange(256)]) + data[position + 1 :]

    damaged: bytes = _damage(rng, data, _SPECIAL_BYTES)
    return damaged


def _damage_text(rng: random.Random, text: str) -> str:
    damaged: str = _damage(rng, text, _SPECIAL_TEXT)
    return damaged


def _pick_scalar(rng: random.Random) -> t.Any:
    text = ''.join(rng.choice(string.printable) for _ in range(rng.randrange(6)))
    numbers = (0, 1, -1, 2**31, 2**53, 2**63 - 1, -(2**63))
    containers: t.Tuple[t.Any, ...] = ([], {}, [None], {'': None})
    return rng.choice((None, True, False, '', text, '\N{BUTTERFLY}', rng.choice(numbers), rng.choice(containers)))


def _damage_value(rng: random.Random, value: t.Any) -> t.Any:
    """Copy a structure with one of its parts replaced, removed or repeated."""
    if not isinstance(value, (dict, list)) or not value or rng.random() < 0.15:
        return _damage_text(rng, value) if isinstance(value, str) and rng.random() < 0.6 else _pick_scalar(rng)

    if isinstance(value, dict):
        changed: t.Dict[str, t.Any] = dict(value)
        key = rng.choice(list(changed))
        if rng.random() < 0.2:
            del changed[key]
        else:
            changed[_damage_text(rng, key) if rng.random() < 0.1 else key] = _damage_value(rng, changed[key])
        return changed

    items: t.List[t.Any] = list(value)
    index = rng.randrange(len(items))
    items[index : index + 1] = rng.choice(([], [items[index]] * 2, [_damage_value(rng, items[index])]))
    return items


def _encode_loosely(value: t.Any) -> bytes:
    """Encode to CBOR what DAG-CBOR can hold, and the rest as null."""
    try:
        return libipld.encode_dag_cbor(value)
    except Exception:  # noqa: BLE001
        return b'\xf6'


_SIGNER: t.Final = Signer(Secp256k1())
_P256_SIGNER: t.Final = Signer(P256())
_DOCUMENT: t.Final[t.Dict[str, t.Any]] = {
    '@context': ['https://www.w3.org/ns/did/v1'],
    'id': ISS,
    'alsoKnownAs': ['at://alice.example.com'],
    'verificationMethod': [
        {
            'id': f'{ISS}#atproto',
            'type': 'Multikey',
            'controller': ISS,
            'publicKeyMultibase': _SIGNER.did_key[len('did:key:') :],
        },
        {'id': '#atproto_label', 'type': 'EcdsaSecp256r1VerificationKey2019', 'controller': ISS},
    ],
    'service': [
        {'id': '#atproto_pds', 'type': 'AtprotoPersonalDataServer', 'serviceEndpoint': 'https://pds.example.com'}
    ],
}

_OLD_DOCUMENT: t.Final[t.Dict[str, t.Any]] = {
    **_DOCUMENT,
    'verificationMethod': [
        {
            'id': '#atproto',
            'type': 'EcdsaSecp256k1VerificationKey2019',
            'controller': ISS,
            'publicKeyMultibase': 'zQYEBzXeuTM9UR3rfvNag6L3RNAs5pQZyYPsomTsgQhsxLdEgCrPTLg'
            'Fna8yqCnxPpNT7DBk6Ym3dgPKNu86vt9GR',
        }
    ],
}


def _generate_query(rng: random.Random) -> str:
    query = 'name=a%20b&pageLimit=5&flag=true&tags=x&tags=y&numbers=-1&actor=did:plc:abc&order=asc'
    return _damage_text(rng, query)


def _parse_query(query: str) -> None:
    params = t.cast('lexicons.EchoParams', ParamsParser(lexicons.EchoParams).parse(query, 8_192))
    params.name.encode('utf-8')


def _generate_token(rng: random.Random) -> str:
    signer = rng.choice((_SIGNER, _P256_SIGNER))
    if rng.random() < 0.3:
        return _damage_text(rng, build_jwt(signer))

    now = int(time.time())
    header = _damage_value(rng, {'typ': 'JWT', 'alg': signer.alg, 'kid': '#atproto'})
    claims = _damage_value(
        rng, {'iss': ISS, 'aud': AUD, 'lxm': LXM, 'iat': now, 'exp': now + 60, 'jti': 'a', 'nbf': now}
    )
    segments = encode_json(header), encode_json(claims)
    return join_segments(*segments, base64url_encode(signer.sign(b'.'.join(segments))))


def _verify_token(token: str) -> None:
    payload = verify_jwt(token, lambda *_: _SIGNER.did_key, AUD, lxm=LXM, max_age=300)
    assert payload.aud == AUD
    assert payload.lxm == LXM


class _Resolver(BaseResolver):
    def __init__(self, document: t.Any) -> None:
        super().__init__()
        self._document = document

    def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        return t.cast('t.Optional[t.Dict[str, t.Any]]', self._document)


def _generate_call(rng: random.Random) -> t.Tuple[str, t.Any]:
    if rng.random() < 0.5:
        return f'Bearer {build_jwt(_SIGNER)}', _damage_value(rng, _DOCUMENT)

    return _damage_text(rng, f'Bearer {_generate_token(rng)}'), _DOCUMENT


def _authenticate(call: t.Tuple[str, t.Any]) -> None:
    authorization, document = call
    request = make_request(LXM, headers={'authorization': authorization})
    credentials = ServiceAuth(AUD, resolver=_Resolver(document)).authenticate(request, LXM)
    assert credentials.did == ISS


_RECORD: t.Final = {
    **post('hello'),
    'langs': ['en'],
    'embed': {'$type': 'app.bsky.embed.record', 'record': {'cid': 'bafyreib2rxk3rw6bvl', 'uri': f'at://{DID}/a.b.c/d'}},
}


def _generate_cbor(rng: random.Random) -> bytes:
    if rng.random() < 0.4:
        return _encode_loosely(_damage_value(rng, _RECORD))

    return _damage_bytes(rng, encode_dag(_RECORD))


def _decode_cbor(data: bytes) -> None:
    decode_dag_multi(data)
    value = decode_dag(data)
    assert decode_dag(encode_dag(value)) == value


def _decode_canonical_cbor(data: bytes) -> None:
    assert encode_dag(decode_dag(data, canonical=True)) == data


@functools.cache
def _create_repository() -> t.Tuple[RepoWriter, t.Any]:
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, f'{index:03}', post(str(index))) for index in range(0, 60, 2)])
    diff = writer.apply([CreateRecord(COLLECTION, '051', post('new')), DeleteRecord(COLLECTION, '020')])
    return writer, diff


def _generate_car(rng: random.Random) -> bytes:
    writer, _ = _create_repository()
    return _damage_bytes(rng, writer.prove_record(COLLECTION, '010'))


def _read_car(data: bytes) -> None:
    CAR.from_bytes(data).get_record(COLLECTION, '010')


def _verify_proof(data: bytes) -> None:
    proof = verify_record_proof(data, DID, SIGNING_KEY, COLLECTION, '010')
    assert proof.value == post('10')


def _generate_blocks(rng: random.Random) -> CAR:
    """Damage the structure of blocks and leave their CIDs."""
    writer, _ = _create_repository()
    car = CAR.from_bytes(writer.export())
    blocks: t.Dict[CID, t.Any] = dict(car.blocks)
    for _ in range(rng.randrange(1, 4)):
        cid = rng.choice(list(blocks))
        blocks[cid] = _damage_value(rng, blocks[cid])

    return CAR(car.root, blocks)


def _read_blocks(car: CAR) -> None:
    car.get_record(COLLECTION, '010')
    list(car.records())


def _generate_commit(rng: random.Random) -> t.Any:
    _, diff = _create_repository()
    return commit_event(diff, blocks=_damage_bytes(rng, diff.car))


def _verify_commit(event: t.Any) -> None:
    _, diff = _create_repository()
    assert verify_commit(event, SIGNING_KEY).commit == diff.commit


def _generate_frame(rng: random.Random) -> bytes:
    identity = {'did': DID, 'handle': 'alice.example.com', 'seq': 5, 'time': '2026-12-05T00:00:00.000Z'}
    header, body = rng.choice((({'op': 1, 't': '#identity'}, identity), ({'op': -1}, {'error': 'A', 'message': 'b'})))
    if rng.random() < 0.4:
        return _damage_bytes(rng, encode_dag(header) + encode_dag(body))
    if rng.random() < 0.3:
        header = _damage_value(rng, header)

    return _encode_loosely(header) + _encode_loosely(_damage_value(rng, body))


def _read_frame(data: bytes) -> None:
    frame = Frame.from_bytes(data)
    if isinstance(frame, MessageFrame) and frame.type == '#identity':
        parse_com_atproto_sync_subscribe_repos_message(frame)


def _generate_body(rng: random.Random) -> bytes:
    body = {
        'repo': DID,
        'validate': True,
        'writes': [
            {'$type': 'com.atproto.repo.applyWrites#create', 'collection': COLLECTION, 'rkey': 'a', 'value': _RECORD},
            {'$type': 'com.atproto.repo.applyWrites#delete', 'collection': COLLECTION, 'rkey': 'b'},
        ],
    }
    if rng.random() < 0.6:
        return json.dumps(_damage_value(rng, body), ensure_ascii=rng.random() < 0.5).encode()

    return _damage_bytes(rng, json.dumps(body).encode())


def _parse_body(data: bytes) -> None:
    body = parse_body(models.ComAtprotoRepoApplyWrites.Data, data, Limits())
    assert body.repo


_COOKIE: t.Final = BrowserCookie(SignedCookie('s' * 32), 'login', 60, is_secure=True)
_COOKIE_CONTENT: t.Final = {'did': ISS, 'id': 'a'}


def _generate_cookies(rng: random.Random) -> str:
    response = XrpcResponse(200)
    _COOKIE.write(response, _COOKIE_CONTENT)
    pair = response.headers['set-cookie'].partition(';')[0]
    return _damage_text(rng, f'theme=dark; {pair}; other="a b"')


def _read_cookies(header: str) -> None:
    content = _COOKIE.read(make_request(LXM, headers={'cookie': header}))
    assert content is None or {**content, 'exp': 0} == {**_COOKIE_CONTENT, 'exp': 0}


def _generate_hops(rng: random.Random) -> t.Tuple[t.Any, str]:
    if rng.random() < 0.5:
        hops = '203.0.113.7, [2001:db8::1]:4711, ::ffff:10.1.2.3, 10.0.0.2:80, unknown'
        return 'x-forwarded-for', _damage_text(rng, hops)

    hops = 'for=203.0.113.7;proto=https;by=10.0.0.1, For="[2001:db8::1]:4711", for=_hidden, for="10.0.0.2"'
    return 'forwarded', _damage_text(rng, hops)


def _find_client(call: t.Tuple[t.Any, str]) -> None:
    header, value = call
    client = TrustedProxies(['10.0.0.0/8'], header=header).find_client('10.0.0.1', Headers({header: value}))
    assert client is not None
    ipaddress.ip_address(client)


def _generate_document(rng: random.Random) -> t.Any:
    document = rng.choice((_DOCUMENT, _OLD_DOCUMENT))
    for _ in range(rng.randrange(1, 4)):
        document = _damage_value(rng, document)

    return document


def _read_document(value: t.Any) -> None:
    if not is_valid_did_doc(value):
        return

    document = DidDocument.from_dict(value)
    document.get_handle()
    document.get_pds_endpoint()
    document.get_kem_key()
    document.to_atproto_data()


def _resolve_document(value: t.Any) -> None:
    data = _Resolver(value).resolve_atproto_data(ISS)
    assert data.did == ISS


_TARGETS: t.Final = (
    _Target('params', _generate_query, _parse_query, (InvalidRequestError,)),
    _Target('json-body', _generate_body, _parse_body, (InvalidRequestError,)),
    _Target('jwt', _generate_token, _verify_token, (InvalidTokenError,), rounds=500),
    _Target('service-auth', _generate_call, _authenticate, (AuthRequiredError,), rounds=300),
    _Target('cookies', _generate_cookies, _read_cookies),
    _Target('forwarded', _generate_hops, _find_client),
    _Target('did-document', _generate_document, _read_document, (MalformedPublicKeyError,)),
    _Target('did-resolver', _generate_document, _resolve_document, (AtProtocolError,)),
    _Target('cbor', _generate_cbor, _decode_cbor, (DAGCBORDecodingError,)),
    _Target('canonical-cbor', _generate_cbor, _decode_canonical_cbor, (DAGCBORDecodingError,)),
    _Target('frame', _generate_frame, _read_frame, (SubscriptionError, DAGCBORDecodingError, ModelError)),
    _Target('car', _generate_car, _read_car, (InvalidCARFile,)),
    _Target('car-blocks', _generate_blocks, _read_blocks, (InvalidCARFile,), rounds=300),
    _Target('record-proof', _generate_car, _verify_proof, (RepoError,)),
    _Target('commit', _generate_commit, _verify_commit, (RepoError,), rounds=300),
)


def _run(target: _Target, value: t.Any) -> bool:
    """Tell whether the value was accepted."""
    started = time.process_time()
    try:
        target.consume(value)
    except target.errors:
        return False
    except Exception as e:
        raise AssertionError(f'{type(e).__name__} instead of a declared error for {value!r:.2000}') from e
    finally:
        assert time.process_time() - started < _MAX_SECONDS, repr(value)[:2000]

    return True


@pytest.mark.parametrize('target', _TARGETS, ids=lambda target: target.name)
def test_damaged_input(target: _Target) -> None:
    rng = random.Random(f'{_SEED}-{target.name}')  # noqa: S311
    rounds = target.rounds * _FACTOR
    accepted = sum(_run(target, target.generate(rng)) for _ in range(rounds))

    # both outcomes have to happen, or the generator tests nothing
    assert 0 < accepted <= rounds
    assert not target.errors or accepted < rounds


@pytest.mark.parametrize('target', _TARGETS, ids=lambda target: target.name)
def test_damaged_input_leaves_nothing_in_memory(target: _Target) -> None:
    rng = random.Random(f'{_SEED}-{target.name}')  # noqa: S311
    values = [target.generate(rng) for _ in range(100)]

    def run_all() -> int:
        for value in values:
            _run(target, value)
        gc.collect()
        return tracemalloc.get_traced_memory()[0]

    tracemalloc.start()
    try:
        run_all()
        before = run_all()
        assert run_all() - before < _MAX_GROWTH
    finally:
        tracemalloc.stop()
