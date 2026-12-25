# ruff: noqa: B008 (dependencies of FastAPI are default values)

import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest
from atproto_server.auth import AsyncAuth
from atproto_server.ext.fastapi import depends, get_request, get_websocket, mount_xrpc
from fastapi import FastAPI, Request, WebSocket


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


app = FastAPI()
auth = UserAuth()

mount_xrpc(app, AsyncXrpcServer())


@app.get('/me')
async def me(user: User = depends(auth, lxm='com.example.me')) -> str:
    return user.did


@app.get('/sync')
def show_sync(number: int, user: User = depends(auth)) -> str:
    return user.did * number


@app.get('/maybe')
async def show_maybe(user: t.Optional[User] = depends(auth.optional())) -> str:
    return user.did if user else ''


@app.get('/annotated')
async def show_annotated(user: te.Annotated[User, depends(auth)]) -> str:
    return user.did


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)
    te.assert_type(get_websocket(ctx), WebSocket)


te.assert_type(depends(auth), User)
