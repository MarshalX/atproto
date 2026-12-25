import typing as t

import typing_extensions as te
from atproto_server import Context, XrpcRequest, XrpcServer
from atproto_server.auth import Auth
from atproto_server.ext.flask import get_request, mount_xrpc, require_auth
from flask import Blueprint, Flask, Request, Response
from flask.views import MethodView


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


app = Flask(__name__)
auth = UserAuth()

mount_xrpc(app, XrpcServer())
mount_xrpc(Blueprint('api', __name__), XrpcServer(), subscriptions='skip')


@app.get('/me')
@require_auth(auth, lxm='com.example.me')
def me(user: User) -> str:
    return user.did


@app.get('/notes/<int:number>')
@require_auth(auth)
def show_note(user: User, number: int) -> t.Dict[str, int]:
    return {user.did: number}


@app.get('/maybe')
@require_auth(auth.optional())
def show_maybe(user: t.Optional[User]) -> str:
    return user.did if user else ''


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), Request)


te.assert_type(me(), t.Union[str, Response])
te.assert_type(show_note(number=1), t.Union[t.Dict[str, int], Response])


class Notes(MethodView):
    @require_auth(auth)
    def get(self, user: User, number: int) -> str:
        return user.did
