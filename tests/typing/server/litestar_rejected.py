"""Handlers that every type checker must refuse."""

from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.litestar import mount_xrpc, provide
from litestar import Litestar


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(Litestar(), XrpcServer())  # pyrefly: ignore[bad-argument-type]
provide(User())  # pyrefly: ignore[bad-argument-type]
provide(auth, lxm=1)  # pyrefly: ignore[bad-argument-type]
