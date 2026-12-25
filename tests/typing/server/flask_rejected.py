"""Views that every type checker must refuse."""

import typing as t

from atproto_server import AsyncXrpcServer, XrpcRequest
from atproto_server.auth import AsyncAuth, Auth
from atproto_server.ext.flask import mount_xrpc, require_auth
from flask import Flask


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


class AsyncUserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(Flask(__name__), AsyncXrpcServer())  # pyrefly: ignore[bad-argument-type]
require_auth(AsyncUserAuth())  # pyrefly: ignore[bad-argument-type]


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def view_1(user: str) -> str:
    return user


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def view_2() -> str:
    return ''


@require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
def view_3(user: User) -> str:
    return user.did


@require_auth(auth)
def view_4(user: User, number: int) -> t.Dict[str, int]:
    return {user.did: number}


view_4(number='1')  # pyrefly: ignore[bad-argument-type]
