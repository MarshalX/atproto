"""Handlers that every type checker must refuse."""

from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth
from atproto_server.ext.falcon import mount_xrpc, require_auth
from falcon import App, Request, Response, asgi


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(App(), AsyncXrpcServer())  # pyrefly: ignore[no-matching-overload]
mount_xrpc(App(), XrpcServer(), subscriptions='off')  # pyrefly: ignore[bad-argument-type]


class Note:
    @require_auth(auth)  # pyrefly: ignore[no-matching-overload]
    def on_get(self, req: Request, resp: Response, user: str) -> None: ...

    @require_auth(auth)  # pyrefly: ignore[no-matching-overload]
    def on_post(self, req: Request, resp: Response) -> None: ...

    @require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
    async def on_put(self, req: asgi.Request, resp: asgi.Response, user: User) -> None: ...
