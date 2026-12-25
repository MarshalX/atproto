import asyncio
import typing as t

from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcResponse, XrpcServer
from atproto_server.auth import AdminCredentials, AsyncBearerAuth, BearerAuth

from tests.test_atproto_server.helpers import AnyServer, make_request


class Caller(t.NamedTuple):
    """Credentials with a DID."""

    did: str


def _verify(token: str) -> t.Union[Caller, AdminCredentials]:
    return Caller(token) if token.startswith('did:') else AdminCredentials(token)


async def _verify_async(token: str) -> t.Union[Caller, AdminCredentials]:
    return _verify(token)


def create_server(is_async: bool, **options: t.Any) -> AnyServer:
    return AsyncXrpcServer(**options) if is_async else XrpcServer(**options)


def create_auth(is_async: bool) -> t.Any:
    """Accept any token. The credentials have a DID if the token is one."""
    return AsyncBearerAuth(_verify_async) if is_async else BearerAuth(_verify)


def create_request(
    server: AnyServer, nsid: str, query: str = '', *, client: t.Optional[str] = '192.0.2.1', **options: t.Any
) -> XrpcRequest:
    request = make_request(nsid, query, is_async=server.is_async, **options)
    request.client = client
    return request


def serve(server: AnyServer, request: XrpcRequest, path: t.Optional[str] = None) -> XrpcResponse:
    """Answer a request to a method, or to a path outside of XRPC."""
    if isinstance(server, AsyncXrpcServer):
        return asyncio.run(server.handle(request) if path is None else server.handle_http_route(path, request))

    return server.handle(request) if path is None else server.handle_http_route(path, request)


def send(server: AnyServer, nsid: str, query: str = '', **options: t.Any) -> XrpcResponse:
    return serve(server, create_request(server, nsid, query, **options))


def bearer(token: str) -> t.Dict[str, str]:
    return {'authorization': f'Bearer {token}'}


def read_all(response: XrpcResponse) -> bytes:
    async def read() -> bytes:
        return b''.join([chunk async for chunk in response.aiter_body()])

    return asyncio.run(read())
