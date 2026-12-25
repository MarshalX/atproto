import asyncio
import typing as t

import pytest
from atproto_crypto.did import private_key_to_did_key
from atproto_identity.did.resolvers.base_resolver import BaseResolver
from atproto_server import AsyncXrpcServer, XrpcServer
from atproto_server.http import XrpcResponse
from atproto_server.well_known import DidService, DidWebDocument, HandleWellKnown
from cryptography.hazmat.primitives.asymmetric import ec

from tests.test_atproto_server.helpers import AnyServer, make_request, read_json

_DID = 'did:web:example.com'
_KEY = private_key_to_did_key(ec.generate_private_key(ec.SECP256K1()))
_MULTIBASE = _KEY[len('did:key:') :]


def get_http_route(
    server: AnyServer, path: str, headers: t.Optional[t.Dict[str, str]] = None, method: str = 'GET'
) -> XrpcResponse:
    request = make_request('', headers=headers, method=method, is_async=server.is_async)
    if isinstance(server, AsyncXrpcServer):
        return asyncio.run(server.handle_http_route(path, request))

    return server.handle_http_route(path, request)


@pytest.fixture(params=[XrpcServer, AsyncXrpcServer])
def server(request: pytest.FixtureRequest) -> AnyServer:
    server: AnyServer = request.param()
    return server


def test_document_with_services_and_keys(server: AnyServer) -> None:
    document = DidWebDocument(
        _DID,
        services=[
            DidService('#bsky_fg', 'BskyFeedGenerator'),
            DidService('#atproto_labeler', 'AtprotoLabeler', 'https://labels.example.com'),
        ],
        keys={'#atproto_label': _KEY},
        handle='example.com',
    )
    server.http_routes.update(document.http_routes)

    response = get_http_route(server, '/.well-known/did.json')

    assert response.status == 200
    assert response.headers['content-type'] == 'application/json'
    assert response.headers['access-control-allow-origin'] == '*'
    assert read_json(response) == {
        '@context': ['https://www.w3.org/ns/did/v1', 'https://w3id.org/security/multikey/v1'],
        'id': _DID,
        'alsoKnownAs': ['at://example.com'],
        'verificationMethod': [
            {
                'id': f'{_DID}#atproto_label',
                'type': 'Multikey',
                'controller': _DID,
                'publicKeyMultibase': _MULTIBASE,
            }
        ],
        'service': [
            {'id': '#bsky_fg', 'type': 'BskyFeedGenerator', 'serviceEndpoint': 'https://example.com'},
            {'id': '#atproto_labeler', 'type': 'AtprotoLabeler', 'serviceEndpoint': 'https://labels.example.com'},
        ],
    }


def test_document_is_read_by_the_resolver() -> None:
    document = DidWebDocument(
        _DID, services=[DidService('#bsky_fg', 'BskyFeedGenerator')], keys={'#atproto': _KEY}, handle='example.com'
    )

    parsed = BaseResolver.validate_did_doc(_DID, document.to_dict())

    assert parsed.get_feed_gen_endpoint() == 'https://example.com'
    assert parsed.get_did_key() == _KEY
    assert parsed.get_handle() == 'example.com'


def test_changes_of_the_copy_do_not_reach_the_document() -> None:
    document = DidWebDocument(_DID, services=[DidService('#a', 'A')])
    document.to_dict()['service'][0]['type'] = 'B'

    assert document.to_dict()['service'][0]['type'] == 'A'


def test_empty_document() -> None:
    assert DidWebDocument(_DID).to_dict() == {'@context': ['https://www.w3.org/ns/did/v1'], 'id': _DID}


@pytest.mark.parametrize(
    ('did', 'endpoint'),
    [('did:web:localhost%3A8000', 'http://localhost:8000'), ('did:web:localhost', 'http://localhost')],
)
def test_document_of_localhost(did: str, endpoint: str) -> None:
    document = DidWebDocument(did, services=[DidService('#a', 'A')]).to_dict()

    assert document['service'][0]['serviceEndpoint'] == endpoint


@pytest.mark.parametrize(
    'did', ['', 'did:plc:abc', 'did:web:', 'did:web:example.com:path', 'did:web:example.com%3A80', f'{_DID}#a', 'a.com']
)
def test_document_of_malformed_did(did: str) -> None:
    with pytest.raises(ValueError, match='is not a did:web'):
        DidWebDocument(did)


@pytest.mark.parametrize(
    'arguments',
    [
        {'services': [DidService('bsky_fg', 'A')]},
        {'services': [DidService('#a', 'A'), DidService('#a', 'B')]},
        {'services': [DidService('#a', 'A', 'example.com')]},
        {'keys': {'atproto': _KEY}},
        {'keys': {'#atproto': _MULTIBASE}},
        {'keys': {'#atproto': 'did:key:z0'}},
        {'keys': {'#atproto': 'did:key:'}},
        {'handle': 'nodots'},
    ],
)
def test_malformed_arguments_of_document(arguments: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValueError, match=r'ID|HTTP URL|did:key|handle'):
        DidWebDocument(_DID, **arguments)


def _get_did(server: AnyServer, host: str) -> XrpcResponse:
    return get_http_route(server, '/.well-known/atproto-did', headers={'host': host})


def test_handles(server: AnyServer) -> None:
    server.http_routes.update(HandleWellKnown({'Alice.example.com': 'did:plc:alice', 'b.com': 'did:plc:b'}).http_routes)

    response = _get_did(server, 'alice.EXAMPLE.com:443')

    assert (response.status, response.body) == (200, b'did:plc:alice')
    assert response.headers['content-type'] == 'text/plain; charset=utf-8'
    assert response.headers['access-control-allow-origin'] == '*'
    assert _get_did(server, 'b.com').body == b'did:plc:b'


@pytest.mark.parametrize('headers', [{}, {'host': 'other.com'}, {'host': ''}])
def test_unknown_handle(server: AnyServer, headers: t.Dict[str, str]) -> None:
    server.http_routes.update(HandleWellKnown({'b.com': 'did:plc:b'}).http_routes)

    assert get_http_route(server, '/.well-known/atproto-did', headers=headers).status == 404


@pytest.mark.parametrize('path', ['/.well-known/did.json', '/.well-known/atproto-did'])
def test_documents_are_only_read(server: AnyServer, path: str) -> None:
    server.http_routes.update(DidWebDocument(_DID).http_routes)
    server.http_routes.update(HandleWellKnown({'b.com': 'did:plc:b'}).http_routes)

    assert get_http_route(server, path, {'host': 'b.com'}, method='HEAD').status == 200
    for method in ('DELETE', 'POST'):
        response = get_http_route(server, path, {'host': 'b.com'}, method=method)
        assert (response.status, response.headers['allow']) == (405, 'GET, HEAD')


@pytest.mark.parametrize('dids', [{'nodots': 'did:plc:b'}, {'b.com': 'b'}])
def test_malformed_handles(dids: t.Dict[str, str]) -> None:
    with pytest.raises(ValueError, match='is not a'):
        HandleWellKnown(dids)
