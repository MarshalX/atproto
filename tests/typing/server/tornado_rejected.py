"""Handlers that every type checker must refuse."""

from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.tornado import mount_xrpc, require_auth
from tornado.web import Application, RequestHandler


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(Application(), XrpcServer())  # pyrefly: ignore[bad-argument-type]


class NoteHandler(RequestHandler):
    @require_auth(auth)  # pyrefly: ignore[bad-argument-type]
    async def handler_1(self, user: str) -> None:
        self.write(user)

    @require_auth(auth)  # pyrefly: ignore[bad-argument-type]
    async def handler_2(self) -> None:
        self.write('')

    @require_auth(auth.optional())  # pyrefly: ignore[bad-argument-type]
    async def handler_3(self, user: User) -> None:
        self.write(user.did)

    @require_auth(auth)  # pyrefly: ignore[bad-argument-type]
    def handler_4(self, user: User) -> None:
        self.write(user.did)
