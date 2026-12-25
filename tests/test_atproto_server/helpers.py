import asyncio
import json
import typing as t

from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcResponse, XrpcServer

AnyServer = t.Union[XrpcServer[t.Any], AsyncXrpcServer[t.Any]]


def make_request(
    nsid: str,
    query: str = '',
    *,
    method: str = 'GET',
    body: bytes = b'',
    headers: t.Optional[t.Mapping[str, str]] = None,
    is_async: bool = False,
) -> XrpcRequest:
    """Create a request without any framework."""
    chunks = [body] if body else []

    def read_chunk() -> bytes:
        return chunks.pop(0) if chunks else b''

    async def read_chunk_async() -> bytes:
        return read_chunk()

    return XrpcRequest(
        method=method,
        nsid=nsid,
        headers=headers or {},
        read_chunk=read_chunk_async if is_async else read_chunk,
        query=query,
    )


def call(server: AnyServer, nsid: str, query: str = '', **kwargs: t.Any) -> XrpcResponse:
    """Call a method of either server."""
    request = make_request(nsid, query, is_async=server.is_async, **kwargs)
    if isinstance(server, AsyncXrpcServer):
        return asyncio.run(server.handle(request))

    return server.handle(request)


def returning(result: object) -> t.Callable[..., t.Any]:
    """Create a handler that ignores its arguments."""

    def handler(*_: object) -> object:
        return result

    return handler


def failing(error: Exception) -> t.Callable[..., t.Any]:
    """Create a function that raises."""

    def function(*_: object) -> t.NoReturn:
        raise error

    return function


def read_json(response: XrpcResponse) -> t.Any:
    assert isinstance(response.body, bytes)
    return json.loads(response.body)
