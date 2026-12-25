import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.litestar import get_request, get_websocket, mount_xrpc, provide
from litestar import Litestar, Request, WebSocket, get
from litestar.di import Provide


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

te.assert_type(provide(auth), Provide)


@get('/me', dependencies={'user': provide(auth, lxm='com.example.me')})
async def me(user: User) -> str:
    return user.did


@get('/maybe', dependencies={'user': provide(auth.optional())})
async def show_maybe(user: t.Optional[User]) -> str:
    return user.did if user else ''


mount_xrpc(Litestar([me, show_maybe]), AsyncXrpcServer())


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request[t.Any, t.Any, t.Any])
    te.assert_type(get_websocket(ctx), WebSocket[t.Any, t.Any, t.Any])
