"""Views that every type checker must refuse."""

from atproto_server import XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth, Auth
from atproto_server.ext.django import require_auth, wrap_asgi_application
from django.core.asgi import get_asgi_application
from django.http import HttpRequest, HttpResponse


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


class AsyncUserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


auth = UserAuth()

wrap_asgi_application(get_asgi_application(), XrpcServer())  # pyrefly: ignore[bad-argument-type]


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def view_1(request: HttpRequest, user: str) -> HttpResponse:
    return HttpResponse(user)


@require_auth(auth)  # pyrefly: ignore[no-matching-overload]
def view_2(request: HttpRequest) -> HttpResponse:
    return HttpResponse('')


@require_auth(auth.optional())  # pyrefly: ignore[no-matching-overload]
async def view_3(request: HttpRequest, user: User) -> HttpResponse:
    return HttpResponse(user.did)


@require_auth(AsyncUserAuth())  # pyrefly: ignore[bad-argument-type]
def view_4(request: HttpRequest, user: User) -> HttpResponse:
    return HttpResponse(user.did)


@require_auth(auth)
def view_5(request: HttpRequest, user: User, number: int) -> HttpResponse:
    return HttpResponse(user.did)


view_5(HttpRequest(), number='1')  # pyrefly: ignore[bad-argument-type]
