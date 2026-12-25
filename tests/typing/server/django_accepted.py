import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, Context, XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth, Auth
from atproto_server.ext.django import get_request, mount_xrpc, require_auth, wrap_asgi_application
from django.core.asgi import get_asgi_application
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import path


class User:
    did: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


class AsyncUserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


class SessionRequest(HttpRequest):
    visits: int = 0


auth = UserAuth()
async_auth = AsyncUserAuth()


@require_auth(auth, lxm='com.example.me')
def me(request: HttpRequest, user: User) -> HttpResponse:
    return HttpResponse(user.did)


@require_auth(auth)
def show_note(request: SessionRequest, user: User, number: int) -> JsonResponse:
    return JsonResponse({user.did: number})


@require_auth(auth.optional())
async def show_maybe(request: HttpRequest, user: t.Optional[User]) -> HttpResponse:
    return HttpResponse(user.did if user else '')


@require_auth(async_auth)
async def show_async(request: HttpRequest, user: User, number: int) -> HttpResponse:
    return HttpResponse(user.did)


urlpatterns = [path('me', me), path('notes/<int:number>', show_note), path('async/<int:number>', show_async)]
mount_xrpc(urlpatterns, XrpcServer())
mount_xrpc(urlpatterns, AsyncXrpcServer())
application = wrap_asgi_application(get_asgi_application(), AsyncXrpcServer(), prefix='/api/xrpc')


def show_request(ctx: Context[None]) -> None:
    te.assert_type(get_request(ctx), HttpRequest)


async def call_views(request: SessionRequest) -> None:
    te.assert_type(me(request), HttpResponse)
    te.assert_type(show_note(request, number=1), t.Union[JsonResponse, HttpResponse])
    te.assert_type(await show_async(request, number=1), HttpResponse)
