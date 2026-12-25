import contextlib
import typing as t
from importlib import metadata

import typing_extensions as te
from atproto_server import AsyncXrpcServer, XrpcServer

from tests.test_atproto_server.conformance.harness import (
    ROUTE_LXM,
    WSGI_FEATURES,
    AnyServer,
    Feature,
    Harness,
    serve_asgi,
    serve_wsgi,
)
from tests.test_atproto_server.ext.django_project import MIDDLEWARE, READ_BODY, use_urls

if t.TYPE_CHECKING:
    from atproto_server.auth import AsyncAuth, Auth


def _get_major_version() -> int:
    try:
        return int(metadata.version('django').partition('.')[0])
    except metadata.PackageNotFoundError:
        return 0


class DjangoWsgiHarness(Harness):
    name = 'django-wsgi'
    is_async = False
    features = WSGI_FEATURES | {Feature.ROUTE_AUTH, Feature.EARLY_READ}
    requires = ('django', 'werkzeug')

    @contextlib.contextmanager
    def serve(self, server: AnyServer, mount: str) -> t.Generator[str, None, None]:
        assert isinstance(server, XrpcServer)

        def create_patterns() -> t.List[t.Any]:
            from atproto_server.ext.django import mount_xrpc

            patterns: t.List[t.Any] = []
            mount_xrpc(patterns, server, subscriptions='skip')
            return patterns

        with use_urls(create_patterns):
            from django.core.wsgi import get_wsgi_application

            with serve_wsgi(get_wsgi_application(), mount) as url:
                yield url

    @te.override
    @contextlib.contextmanager
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.Generator[str, None, None]:
        assert isinstance(server, XrpcServer)

        def create_patterns() -> t.List[t.Any]:
            from atproto_server.ext.django import mount_xrpc, require_auth
            from django.http import HttpRequest, HttpResponse
            from django.urls import path

            guard = require_auth(t.cast('Auth[str]', auth), lxm=ROUTE_LXM)

            @guard
            def me(_: HttpRequest, user: str) -> HttpResponse:
                return HttpResponse(user)

            def show_open(_: HttpRequest) -> HttpResponse:
                return HttpResponse('open')

            patterns: t.List[t.Any] = [path('me', me), path('open', show_open)]
            mount_xrpc(patterns, server)
            return patterns

        with use_urls(create_patterns, MIDDLEWARE=[*MIDDLEWARE, READ_BODY]):
            from django.core.wsgi import get_wsgi_application

            with serve_wsgi(get_wsgi_application()) as url:
                yield url


class DjangoAsgiHarness(Harness):
    name = 'django-asgi'
    is_async = True
    # Django receives the whole request body before it calls a view, and notices a disconnect since version 5
    features = frozenset(Feature) - (
        {Feature.STREAMED_REQUEST}
        if _get_major_version() >= 5
        else {Feature.STREAMED_REQUEST, Feature.STREAMED_RESPONSE, Feature.CANCELLATION}
    )
    requires = ('django', 'uvicorn')

    @contextlib.contextmanager
    def serve(self, server: AnyServer, mount: str) -> t.Generator[str, None, None]:
        assert isinstance(server, AsyncXrpcServer)

        def create_patterns() -> t.List[t.Any]:
            from atproto_server.ext.django import mount_xrpc

            patterns: t.List[t.Any] = []
            mount_xrpc(patterns, server)
            return patterns

        with use_urls(create_patterns):
            from atproto_server.ext.django import wrap_asgi_application
            from django.core.asgi import get_asgi_application

            with serve_asgi(wrap_asgi_application(get_asgi_application(), server), mount) as url:
                yield url

    @te.override
    @contextlib.contextmanager
    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.Generator[str, None, None]:
        assert isinstance(server, AsyncXrpcServer)

        def create_patterns() -> t.List[t.Any]:
            from atproto_server.ext.django import mount_xrpc, require_auth
            from django.http import HttpRequest, HttpResponse
            from django.urls import path

            guard = require_auth(t.cast('AsyncAuth[str]', auth), lxm=ROUTE_LXM)

            @guard
            async def me(_: HttpRequest, user: str) -> HttpResponse:
                return HttpResponse(user)

            async def show_open(_: HttpRequest) -> HttpResponse:
                return HttpResponse('open')

            patterns: t.List[t.Any] = [path('me', me), path('open', show_open)]
            mount_xrpc(patterns, server)
            return patterns

        with use_urls(create_patterns, MIDDLEWARE=[*MIDDLEWARE, READ_BODY]):
            from atproto_server.ext.django import wrap_asgi_application
            from django.core.asgi import get_asgi_application

            application = wrap_asgi_application(get_asgi_application(), server)
            with serve_asgi(_record_lifespan(application, events)) as url:
                yield url


def _record_lifespan(application: t.Callable[..., t.Any], events: t.List[str]) -> t.Callable[..., t.Any]:
    """Wrap the application like an ASGI middleware with hooks, as Django has none of its own."""

    async def wrapped(scope: t.Any, receive: t.Any, send: t.Any) -> None:
        if scope['type'] != 'lifespan':
            await application(scope, receive, send)
            return

        events.append('app started')
        await application(scope, receive, send)
        events.append('app stopped')

    return wrapped
