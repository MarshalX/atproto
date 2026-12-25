"""Handlers that every type checker must refuse."""

from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.quart import mount_xrpc, require_auth
from quart import Quart


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(Quart(__name__), XrpcServer())  # pyrefly: ignore[bad-argument-type]


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
async def handler_1(user: str) -> str:
    return user


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
async def handler_2() -> str:
    return ''


@require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
async def handler_3(user: User) -> str:
    return user.did


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def handler_4(user: User) -> str:
    return user.did
