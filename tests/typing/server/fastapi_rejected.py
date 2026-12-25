# ruff: noqa: B008 (dependencies of FastAPI are default values)

"""Handlers that every type checker must refuse."""

from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.fastapi import depends, mount_xrpc
from fastapi import FastAPI


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(FastAPI(), XrpcServer())  # pyrefly: ignore[bad-argument-type]
depends(User())  # pyrefly: ignore[bad-argument-type]


async def handler_1(user: str = depends(auth)) -> str:  # pyrefly: ignore[bad-function-definition]
    return user


async def handler_2(user: User = depends(auth.optional())) -> str:  # pyrefly: ignore[bad-function-definition]
    return user.did
