import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.tornado import get_request, mount_xrpc, require_auth
from tornado.httputil import HTTPServerRequest
from tornado.web import Application, RequestHandler


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()


class NoteHandler(RequestHandler):
    @require_auth(auth, lxm='com.example.me')
    async def show(self, user: User, number: str) -> None:
        self.write(user.did + number)

    @require_auth(auth.optional())
    async def show_maybe(self, user: t.Optional[User]) -> None:
        self.write(user.did if user else '')


async def call(handler: NoteHandler) -> None:
    await handler.show('1')
    await handler.show_maybe()


mount_xrpc(Application(), AsyncXrpcServer(), root_path='/api')


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), HTTPServerRequest)
