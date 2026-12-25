"""Handlers that every type checker must refuse."""

from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.starlette import mount_xrpc, require_auth
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(Starlette(), XrpcServer())  # pyrefly: ignore[bad-argument-type]


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
async def handler_1(request: Request, user: str) -> Response:
    return Response(user)


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
async def handler_2(request: Request) -> Response:
    return Response()


@require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
async def handler_3(request: Request, user: User) -> Response:
    return Response(user.did)


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def handler_4(request: Request, user: User) -> Response:
    return Response(user.did)
