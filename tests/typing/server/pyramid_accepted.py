import typing as t

from atproto_server import Context, XrpcRequest, XrpcServer
from atproto_server.auth import Auth
from atproto_server.ext.pyramid import get_request, mount_xrpc, require_auth


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

mount_xrpc(t.cast('t.Any', None), XrpcServer(), subscriptions='skip')


@require_auth(auth, lxm='com.example.me')
def me(request: t.Any, user: User) -> str:
    return user.did


@require_auth(auth.optional())
def show_maybe(request: t.Any, user: t.Optional[User]) -> t.Dict[str, str]:
    return {'did': user.did if user else ''}


def show_request(ctx: Context[None]) -> None:
    me(get_request(ctx))
    show_maybe(get_request(ctx))


class Notes:
    def __init__(self, request: t.Any) -> None:
        self.request = request

    @require_auth(auth)
    def show(self, user: User) -> str:
        return user.did


@require_auth(auth)
def show_context(context: t.Any, request: t.Any, user: User) -> str:
    return user.did


Notes(None).show()
