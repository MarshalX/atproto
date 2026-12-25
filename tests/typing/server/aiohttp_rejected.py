"""Handlers that every type checker must refuse."""

from aiohttp import web
from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.aiohttp import mount_xrpc, require_auth


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(web.Application(), XrpcServer())  # pyrefly: ignore[bad-argument-type]


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
async def handler_1(request: web.Request, user: str) -> web.Response:
    return web.Response(text=user)


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
async def handler_2(request: web.Request) -> web.Response:
    return web.Response()


@require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
async def handler_3(request: web.Request, user: User) -> web.Response:
    return web.Response(text=user.did)


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def handler_4(request: web.Request, user: User) -> web.Response:
    return web.Response(text=user.did)
