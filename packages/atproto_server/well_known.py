"""Documents that identify a service: its DID document and the DID of a handle."""

import copy
import re
import typing as t
from dataclasses import dataclass

from atproto_core._syntax import is_handle
from atproto_core.uri.space import is_did
from atproto_crypto.consts import DID_KEY_PREFIX
from atproto_crypto.did import parse_did_key
from atproto_crypto.exceptions import DidKeyError

from atproto_server.exceptions import NotFoundError
from atproto_server.http import READ_METHODS, XrpcRequest, XrpcResponse, check_http_method

DID_DOCUMENT_PATH: t.Final = '/.well-known/did.json'
HANDLE_PATH: t.Final = '/.well-known/atproto-did'

_DID_CONTEXT: t.Final = 'https://www.w3.org/ns/did/v1'
_MULTIKEY_CONTEXT: t.Final = 'https://w3id.org/security/multikey/v1'

_DID_WEB_REGEX: t.Final = re.compile(
    r'did:web:(?P<host>[a-zA-Z0-9_-]{1,63}(?:\.[a-zA-Z0-9_-]{1,63})+|(?P<localhost>localhost)(?:%3A(?P<port>[0-9]{1,5}))?)'
)
_FRAGMENT_REGEX: t.Final = re.compile(r'#[A-Za-z0-9._-]+')
_ENDPOINT_REGEX: t.Final = re.compile(r'https?://[^\s/?#]+[^\s?#]*')

# browsers resolve DIDs and handles too
_PUBLIC_HEADERS: t.Final = {'access-control-allow-origin': '*'}

_HttpRoutes = t.Mapping[str, t.Callable[[XrpcRequest], XrpcResponse]]


@dataclass(frozen=True)
class DidService:
    """Service in a DID document.

    Attributes:
        id: ID that clients look for, such as ``#bsky_fg``.
        type: Type that clients expect, such as ``BskyFeedGenerator``.
        endpoint: URL of the service. The host of the DID by default.
    """

    id: str
    type: str
    endpoint: t.Optional[str] = None


class DidWebDocument:
    """DID document of a ``did:web``, served at ``/.well-known/did.json``.

    Add it to a server of either kind with ``server.http_routes.update(document.http_routes)``.

    Args:
        did: DID of this server, such as ``did:web:example.com``.
        services: Services that the DID offers.
        keys: Public keys as ``did:key`` by their ID, such as ``#atproto`` or ``#atproto_label``.
        handle: Handle of the DID, if it is also an account.

    Raises:
        :class:`ValueError`: An argument is malformed, or two services have the same ID.
    """

    def __init__(
        self,
        did: str,
        *,
        services: t.Sequence[DidService] = (),
        keys: t.Optional[t.Mapping[str, str]] = None,
        handle: t.Optional[str] = None,
    ) -> None:
        origin = _get_origin(did)
        if handle is not None and not is_handle(handle):
            raise ValueError(f'{handle!r} is not a handle')
        if len({service.id for service in services}) != len(services):
            raise ValueError('Two services have the same ID')

        document: t.Dict[str, t.Any] = {'@context': [_DID_CONTEXT], 'id': did}
        if handle is not None:
            document['alsoKnownAs'] = [f'at://{handle}']
        if keys:
            document['@context'].append(_MULTIKEY_CONTEXT)
            document['verificationMethod'] = [_format_key(did, key_id, key) for key_id, key in keys.items()]
        if services:
            document['service'] = [_format_service(service, origin) for service in services]

        self._document = document

    def to_dict(self) -> t.Dict[str, t.Any]:
        """Get the document as it is served."""
        return copy.deepcopy(self._document)

    @property
    def http_routes(self) -> _HttpRoutes:
        """Handler by path."""
        return {DID_DOCUMENT_PATH: self._serve}

    def _serve(self, request: XrpcRequest) -> XrpcResponse:
        check_http_method(request, READ_METHODS)
        return XrpcResponse.from_json(self._document, headers=_PUBLIC_HEADERS)


class HandleWellKnown:
    """Proof of handles, served at ``/.well-known/atproto-did``.

    Add it to a server of either kind with ``server.http_routes.update(well_known.http_routes)``.

    Args:
        dids: DID of every handle that points to this server. The ``Host`` header selects the handle, so a proxy
            in front of the server must keep it.

    Raises:
        :class:`ValueError`: A handle or a DID is malformed.
    """

    def __init__(self, dids: t.Mapping[str, str]) -> None:
        for handle, did in dids.items():
            if not is_handle(handle):
                raise ValueError(f'{handle!r} is not a handle')
            if not is_did(did):
                raise ValueError(f'{did!r} is not a DID')

        self._dids = {handle.lower(): did for handle, did in dids.items()}

    @property
    def http_routes(self) -> _HttpRoutes:
        """Handler by path."""
        return {HANDLE_PATH: self._serve}

    def _serve(self, request: XrpcRequest) -> XrpcResponse:
        check_http_method(request, READ_METHODS)
        host = request.headers.get('host', '').partition(':')[0].lower()
        did = self._dids.get(host)
        if did is None:
            raise NotFoundError('Handle not found')

        return XrpcResponse(headers={'content-type': 'text/plain; charset=utf-8', **_PUBLIC_HEADERS}, body=did.encode())


def _get_did_routes(did: str, service: DidService, keys: t.Optional[t.Mapping[str, str]] = None) -> _HttpRoutes:
    """Get the routes of the document of a service. There are none unless its DID is a ``did:web``."""
    return DidWebDocument(did, services=[service], keys=keys).http_routes if did.startswith('did:web:') else {}


def _get_origin(did: str) -> str:
    match = _DID_WEB_REGEX.fullmatch(did)
    if match is None:
        raise ValueError(f'{did!r} is not a did:web of a host')
    if match['localhost']:
        return f'http://localhost:{match["port"]}' if match['port'] else 'http://localhost'

    return f'https://{match["host"]}'


def _check_fragment(value: str) -> None:
    if not _FRAGMENT_REGEX.fullmatch(value):
        raise ValueError(f'{value!r} is not an ID such as "#atproto"')


def _format_key(did: str, key_id: str, did_key: str) -> t.Dict[str, str]:
    _check_fragment(key_id)
    try:
        parse_did_key(did_key)
    except (DidKeyError, ValueError) as e:
        raise ValueError(f'Key {key_id} must be a did:key') from e

    return {
        'id': f'{did}{key_id}',
        'type': 'Multikey',
        'controller': did,
        'publicKeyMultibase': did_key[len(DID_KEY_PREFIX) :],
    }


def _format_service(service: DidService, origin: str) -> t.Dict[str, str]:
    _check_fragment(service.id)
    endpoint = origin if service.endpoint is None else service.endpoint
    if not _ENDPOINT_REGEX.fullmatch(endpoint):
        raise ValueError(f'Endpoint of {service.id} must be an HTTP URL')

    return {'id': service.id, 'type': service.type, 'serviceEndpoint': endpoint}
