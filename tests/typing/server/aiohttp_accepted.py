import typing as t

import typing_extensions as te
from aiohttp import web
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.aiohttp import get_request, mount_xrpc, require_auth


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


app = web.Application()
routes = web.RouteTableDef()
auth = UserAuth()

mount_xrpc(app, AsyncXrpcServer())


@routes.get('/me')
@require_auth(auth, lxm='com.example.me')
async def me(request: web.Request, user: User) -> web.Response:
    return web.Response(text=user.did)


@routes.get('/maybe')
@require_auth(auth.optional())
async def show_maybe(request: web.Request, user: t.Optional[User]) -> web.StreamResponse:
    return web.Response(text=user.did if user else '')


@routes.view('/view')
class Me(web.View):
    @require_auth(auth)
    async def get(self, user: User) -> web.Response:
        return web.Response(text=f'{self.request.path} {user.did}')


class Notes:
    @require_auth(auth)
    async def show(self, request: web.Request, user: User) -> web.Response:
        return web.Response(text=user.did)


app.router.add_get('/notes', Notes().show)


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), web.Request)
