"""Views that every type checker must refuse."""

import typing as t

from atproto_server import XrpcRequest
from atproto_server.auth import Auth
from atproto_server.ext.pyramid import require_auth


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def view_1(request: t.Any, user: str) -> str:
    return user


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def view_2(request: t.Any) -> str:
    return ''


@require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
def view_3(request: t.Any, user: User) -> str:
    return user.did
