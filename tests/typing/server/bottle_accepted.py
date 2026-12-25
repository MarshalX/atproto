import typing as t

from atproto_server import XrpcRequest
from atproto_server.auth import Auth
from atproto_server.ext.bottle import require_auth


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()


@require_auth(auth, lxm='com.example.me')
def me(user: User) -> str:
    return user.did


@require_auth(auth)
def show_note(user: User, number: int) -> t.Dict[str, int]:
    return {user.did: number}


@require_auth(auth.optional())
def show_maybe(user: t.Optional[User]) -> str:
    return user.did if user else ''


me()
show_note(number=1)


class Notes:
    @require_auth(auth)
    def show(self, user: User, number: int) -> str:
        return user.did


Notes().show(number=1)
