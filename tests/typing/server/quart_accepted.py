import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.quart import get_request, get_websocket, mount_xrpc, require_auth
from quart import Quart
from quart.views import MethodView
from quart.wrappers import Request, Websocket


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


app = Quart(__name__)
auth = UserAuth()

mount_xrpc(app, AsyncXrpcServer())


@app.get('/me')
@require_auth(auth, lxm='com.example.me')
async def me(user: User) -> str:
    return user.did


@app.get('/notes/<int:number>')
@require_auth(auth)
async def show_note(user: User, number: int) -> str:
    return user.did * number


@app.get('/maybe')
@require_auth(auth.optional())
async def show_maybe(user: t.Optional[User]) -> str:
    return user.did if user else ''


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)
    te.assert_type(get_websocket(ctx), Websocket)


class Notes(MethodView):
    @require_auth(auth)
    async def get(self, user: User, number: int) -> str:
        return user.did
