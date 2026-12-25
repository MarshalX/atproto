import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth, Auth
from atproto_server.ext.falcon import get_request, mount_xrpc, require_auth
from falcon import App, Request, Response, asgi


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


class SyncUserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()
sync_auth = SyncUserAuth()

mount_xrpc(App(), XrpcServer(), subscriptions='skip')
mount_xrpc(asgi.App(), AsyncXrpcServer())


class Note:
    @require_auth(sync_auth, lxm='com.example.me')
    def on_get(self, req: Request, resp: Response, user: User, number: int) -> None:
        resp.text = user.did * number

    @require_auth(sync_auth.optional())
    def on_post(self, req: Request, resp: Response, user: t.Optional[User]) -> None:
        resp.text = user.did if user else ''


class AsyncNote:
    @require_auth(auth)
    async def on_get(self, req: asgi.Request, resp: asgi.Response, user: User, number: int) -> None:
        resp.text = user.did * number


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)
    te.assert_type(get_request(ctx, asgi.Request), asgi.Request)


def call(req: Request, resp: Response) -> None:
    Note().on_get(req, resp, number=1)
