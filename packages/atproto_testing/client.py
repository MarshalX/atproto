"""SDK clients connected to a server in the same process."""

import typing as t
from urllib.parse import unquote

import httpx
import typing_extensions as te
from atproto_client import AsyncClient, Client
from atproto_client.request import AsyncRequest, Request
from atproto_server.async_server import AsyncXrpcServer
from atproto_server.server import XrpcServer

from atproto_testing._server import AnyServer, authorize, copy_server
from atproto_testing.identities import Identity

BASE_URL: t.Final = 'http://testserver'


@t.overload
def test_client(
    server: XrpcServer[t.Any],
    *,
    as_: t.Optional[Identity] = None,
    headers: t.Optional[t.Mapping[str, str]] = None,
    auth: t.Optional[httpx.Auth] = None,
) -> Client: ...


@t.overload
def test_client(
    server: AsyncXrpcServer[t.Any],
    *,
    as_: t.Optional[Identity] = None,
    headers: t.Optional[t.Mapping[str, str]] = None,
    auth: t.Optional[httpx.Auth] = None,
) -> AsyncClient: ...


def test_client(
    server: AnyServer,
    *,
    as_: t.Optional[Identity] = None,
    headers: t.Optional[t.Mapping[str, str]] = None,
    auth: t.Optional[httpx.Auth] = None,
) -> t.Union[Client, AsyncClient]:
    """Get a client whose requests go straight to the server, without a network.

    Output that does not match its lexicon fails the request. Lifespans belong to the server and not to its clients:
    start them with :func:`run_lifespans` when handlers depend on them. For subscriptions use :func:`subscribe`.

    Args:
        server: Server to test. It is not changed. Everything must be registered before.
        as_: Account that signs a service token for every called method. :class:`ServiceAuth` of the server, also inside
            of ``optional()``, ``require()`` and ``any_of()``, resolves DIDs with the identities of this account.
        headers: Headers of every request.
        auth: ``httpx`` authentication of every request.

    Returns:
        :obj:`atproto_client.Client` or :obj:`atproto_client.AsyncClient`: Client of the same kind as the server.

    Raises:
        :class:`ValueError`: Both ``as_`` and ``auth`` are given.
    """
    if as_ is not None and auth is not None:
        raise ValueError('Pass either `as_` or `auth`')

    server = copy_server(server, as_)
    if as_ is not None:
        auth = _ServiceTokens(server, as_)

    if isinstance(server, XrpcServer):
        wsgi_transport = httpx.WSGITransport(server.wsgi(subscriptions='skip').serve)
        client = Client(BASE_URL, Request(transport=wsgi_transport, auth=auth))
        client.request.set_additional_headers(dict(headers or {}))
        return client

    asgi_transport = httpx.ASGITransport(server.asgi().serve)
    async_client = AsyncClient(BASE_URL, AsyncRequest(transport=asgi_transport, auth=auth))
    async_client.request.set_additional_headers(dict(headers or {}))
    return async_client


# keeps pytest from collecting the function in modules that import it
vars(test_client)['__test__'] = False


class _ServiceTokens(httpx.Auth):
    """Signs a new token for every request."""

    def __init__(self, server: AnyServer, identity: Identity) -> None:
        self._server = server
        self._identity = identity

    @te.override
    def auth_flow(self, request: httpx.Request) -> t.Generator[httpx.Request, httpx.Response, None]:
        nsid = unquote(request.url.path).rpartition('/')[2]
        request.headers.update(authorize(self._server, self._identity, nsid))
        yield request
