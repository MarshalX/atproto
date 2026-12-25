import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.blacksheep import get_request, mount_xrpc, require_auth
from blacksheep import Application, Request
from blacksheep.server.controllers import Controller


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


app = Application()
auth = UserAuth()

mount_xrpc(app, AsyncXrpcServer())


@app.router.get('/me')
@require_auth(auth, lxm='com.example.me')
async def me(request: Request, user: User) -> str:
    return user.did


@app.router.get('/notes/<int:number>')
@require_auth(auth)
async def show_note(request: Request, user: User, number: int) -> str:
    return user.did * number


@app.router.get('/maybe')
@require_auth(auth.optional())
async def show_maybe(request: Request, user: t.Optional[User]) -> str:
    return user.did if user else ''


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)


class Notes(Controller):
    @require_auth(auth)
    async def show(self, request: Request, user: User, number: int) -> str:
        return user.did
