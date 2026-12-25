import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.sanic import get_request, mount_xrpc, require_auth
from sanic import HTTPResponse, Request, Sanic
from sanic.response import text
from sanic.views import HTTPMethodView


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


app = Sanic('app')
auth = UserAuth()

mount_xrpc(app, AsyncXrpcServer())


@app.get('/me')
@require_auth(auth, lxm='com.example.me')
async def me(request: Request, user: User) -> HTTPResponse:
    return text(user.did)


@app.get('/notes/<int:number>')
@require_auth(auth)
async def show_note(request: Request, user: User, number: int) -> HTTPResponse:
    return text(user.did * number)


@app.get('/maybe')
@require_auth(auth.optional())
async def show_maybe(request: Request, user: t.Optional[User]) -> HTTPResponse:
    return text(user.did if user else '')


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)


class Notes(HTTPMethodView):
    @require_auth(auth)
    async def get(self, request: Request, user: User, number: int) -> HTTPResponse:
        return HTTPResponse(user.did)
