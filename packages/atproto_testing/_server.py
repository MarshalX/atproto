"""Preparation of a server for one client of a test."""

import copy
import typing as t
from dataclasses import replace

from atproto_server.async_server import AsyncXrpcServer
from atproto_server.auth.base import AnyAuth, map_auth
from atproto_server.auth.service import AsyncServiceAuth, ServiceAuth
from atproto_server.routing import normalize_nsid
from atproto_server.server import XrpcServer

from atproto_testing.identities import Identities, Identity

if t.TYPE_CHECKING:
    from atproto_server.proxy import ProxyBase

AnyServer = t.Union[XrpcServer[t.Any], AsyncXrpcServer[t.Any]]
ServerT = t.TypeVar('ServerT', bound=AnyServer)


def copy_server(server: ServerT, identity: t.Optional[Identity]) -> ServerT:
    """Get a server that is strict about its output and knows the caller."""
    server = copy.copy(server)
    server.validate_output = 'raise'
    if identity is not None:
        server.routes = {
            nsid: replace(route, auth=_trust(route.auth, identity.identities)) for nsid, route in server.routes.items()
        }
        server.proxy = _trust_proxy(server.proxy, identity.identities)

    return server


def _trust_proxy(proxy: 't.Optional[ProxyBase]', identities: Identities) -> 't.Optional[ProxyBase]':
    if proxy is None:
        return None

    proxy = copy.copy(proxy)
    proxy.auth = _trust(proxy.auth, identities)
    return proxy


def _trust(auth: AnyAuth[t.Any], identities: Identities) -> AnyAuth[t.Any]:
    def replace_resolver(auth: AnyAuth[t.Any]) -> AnyAuth[t.Any]:
        if isinstance(auth, ServiceAuth):
            return auth.with_resolver(identities.resolver)
        if isinstance(auth, AsyncServiceAuth):
            return auth.with_resolver(identities.async_resolver)

        return auth

    return map_auth(auth, replace_resolver)


def authorize(server: AnyServer, identity: Identity, nsid: str) -> t.Dict[str, str]:
    """Get the headers with a token for a method. There are none when the method does not take service tokens."""
    nsid = normalize_nsid(nsid)
    handler = server.routes.get(nsid) or server.proxy
    if handler is None:
        return {}

    audiences: t.List[str] = []

    def collect(auth: AnyAuth[t.Any]) -> AnyAuth[t.Any]:
        if isinstance(auth, (ServiceAuth, AsyncServiceAuth)):
            audiences.extend(auth.audiences)

        return auth

    map_auth(handler.auth, collect)
    if not audiences:
        return {}

    return {'authorization': f'Bearer {identity.create_service_token(min(audiences), nsid)}'}
