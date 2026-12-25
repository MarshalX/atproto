import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.starlette import get_request, get_websocket, mount_xrpc, require_auth
from starlette.applications import Starlette
from starlette.endpoints import HTTPEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.websockets import WebSocket


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()


@require_auth(auth, lxm='com.example.me')
async def me(request: Request, user: User) -> JSONResponse:
    return JSONResponse(user.did)


@require_auth(auth.optional())
async def show_maybe(request: Request, user: t.Optional[User]) -> Response:
    return Response(user.did if user else '')


mount_xrpc(Starlette(routes=[Route('/me', me), Route('/maybe', show_maybe)]), AsyncXrpcServer())


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)
    te.assert_type(get_websocket(ctx), WebSocket)


class Me(HTTPEndpoint):
    @require_auth(auth)
    async def get(self, request: Request, user: User) -> Response:
        return Response(user.did)
