import functools
import sys
import types
import typing as t

import pytest
from atproto_client import models
from atproto_server import AsyncXrpcRouter, AsyncXrpcServer, Context, XrpcRequest, XrpcRouter, XrpcServer
from atproto_server.auth import NO_AUTH, AsyncAuth, Auth
from atproto_server.exceptions import ForbiddenError
from atproto_server.params import ParamsParser
from atproto_server.routing import get_method

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import call, read_json, returning


class NameAuth(Auth[str]):
    def __init__(self, name: str) -> None:
        self._name = name

    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return self._name


class AsyncNameAuth(AsyncAuth[str]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return 'async'


class EmptyAuth(Auth[str]):
    """Refuses everybody, and is falsy as a collection without items."""

    def __len__(self) -> int:
        return 0

    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        raise ForbiddenError


@pytest.mark.parametrize('server_type', [XrpcServer, AsyncXrpcServer])
def test_falsy_authentication_still_protects(server_type: t.Any) -> None:
    by_default = server_type(prefix_auth=EmptyAuth())
    by_default.add(lexicons.PING, whoami)
    by_method = server_type()
    by_method.add(lexicons.PING, whoami, auth=EmptyAuth())

    assert call(by_default, 'com.example.ping').status == 403
    assert call(by_method, 'com.example.ping').status == 403


@pytest.mark.parametrize('name', ['on_error', 'health'])
def test_sync_server_refuses_asynchronous_callbacks(name: str) -> None:
    with pytest.raises(TypeError, match='asynchronous'):
        XrpcServer(**{name: t.cast('t.Any', _coroutine)})


def whoami(ctx: Context[t.Any]) -> lexicons.PingResponse:
    return lexicons.PingResponse(message=str(ctx.auth))


async def _coroutine(ctx: Context[None]) -> lexicons.PingResponse:
    return lexicons.PingResponse(message='')


async def _async_generator(ctx: Context[None]) -> t.AsyncIterator[lexicons.PingResponse]:
    yield lexicons.PingResponse(message='')


class _AsyncCallable:
    async def __call__(self, ctx: Context[None]) -> lexicons.PingResponse:
        return lexicons.PingResponse(message='')


@pytest.mark.parametrize(
    'handler',
    [_coroutine, _async_generator, _AsyncCallable(), functools.partial(_coroutine)],
)
def test_sync_server_refuses_asynchronous_handlers(handler: t.Any) -> None:
    with pytest.raises(TypeError, match='AsyncXrpcServer'):
        XrpcServer().add(lexicons.PING, handler)


def test_sync_server_refuses_asynchronous_parts() -> None:
    server: t.Any = XrpcServer()

    with pytest.raises(TypeError, match='authenticate'):
        XrpcServer(prefix_auth=t.cast('t.Any', AsyncNameAuth()))
    with pytest.raises(TypeError, match='authenticate'):
        server.query(lexicons.PING, auth=AsyncNameAuth())
    with pytest.raises(TypeError, match='Middleware'):
        server.middleware(_coroutine)
    with pytest.raises(TypeError, match='Lifespan'):
        server.lifespan(_async_generator)
    with pytest.raises(TypeError, match='mixed'):
        server.include(AsyncXrpcRouter())


def test_async_server_takes_synchronous_auth() -> None:
    server = AsyncXrpcServer()
    server.query(lexicons.PING, auth=NameAuth('sync'))(whoami)

    assert read_json(call(server, 'com.example.ping')) == {'message': 'sync'}


def test_method_is_registered_once() -> None:
    server = XrpcServer()
    server.query(lexicons.PING)(whoami)

    with pytest.raises(ValueError, match=r'com\.example\.ping'):
        server.query(lexicons.PING)(whoami)


def test_kind_of_the_method_is_checked() -> None:
    server: t.Any = XrpcServer()

    with pytest.raises(TypeError, match='is a procedure'):
        server.query(lexicons.CREATE)
    with pytest.raises(TypeError, match='no raw input'):
        server.procedure(lexicons.CREATE, stream=True)
    with pytest.raises(TypeError):
        server.query(types.SimpleNamespace())


def test_arguments_of_the_handler_are_checked() -> None:
    with pytest.raises(TypeError, match=r'com\.example\.echo'):
        XrpcServer().add(lexicons.ECHO, whoami)


def test_decorator_returns_the_handler() -> None:
    assert XrpcServer().query(lexicons.PING)(whoami) is whoami


def test_router_keeps_its_auth_and_middleware() -> None:
    order: t.List[str] = []

    def note(name: str) -> t.Callable[..., t.Any]:
        def middleware(ctx: Context[object], call_next: t.Any) -> t.Any:
            order.append(name)
            return call_next(ctx)

        return middleware

    router = XrpcRouter(prefix_auth=NameAuth('router'))
    router.middleware(note('router'))
    router.query(lexicons.PING, middleware=[note('method')])(whoami)
    router.query(lexicons.WAIT, auth=NO_AUTH)(whoami)

    server = XrpcServer(prefix_auth=NameAuth('server'))
    server.query(lexicons.WHOAMI)(whoami)
    server.include(router)
    server.middleware(note('server'))

    assert read_json(call(server, 'com.example.ping')) == {'message': 'router'}
    assert order == ['server', 'router', 'method']
    assert read_json(call(server, 'com.example.wait')) == {'message': 'None'}
    assert read_json(call(server, 'com.example.whoami')) == {'message': 'server'}


def test_included_router_is_frozen() -> None:
    router = XrpcRouter()
    XrpcServer().include(router)

    with pytest.raises(RuntimeError, match='already included'):
        router.query(lexicons.PING)(whoami)


def test_missing_methods() -> None:
    module = types.ModuleType('generated_models')
    ids_type = type('_Ids', (), {'Ping': 'com.example.ping', 'Echo': 'com.example.echo', 'Defs': 'com.example.defs'})
    ids_type.__module__ = module.__name__
    vars(module).update(Ping=lexicons.PING, Echo=lexicons.ECHO, Defs=types.ModuleType('defs'))

    server = XrpcServer()
    server.query(lexicons.PING)(whoami)
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(sys.modules, module.__name__, module)

        assert server.missing(ids_type()) == ['com.example.echo']
        assert server.missing(ids_type(), 'app.bsky') == []


def test_wsgi_needs_consent_to_skip_subscriptions() -> None:
    server = XrpcServer()
    server.add(lexicons.SUBSCRIBE, returning(iter(())))

    with pytest.raises(RuntimeError, match='serve_subscriptions'):
        server.wsgi()

    server.wsgi(subscriptions='skip')


_GENERATED_METHODS: t.Final = [
    module
    for module in (getattr(models, name, None) for name in vars(type(models.ids)) if not name.startswith('_'))
    if hasattr(module, 'Main')
]


@pytest.mark.parametrize('server_type', [XrpcServer, AsyncXrpcServer])
def test_every_generated_method_can_be_registered(server_type: t.Any) -> None:
    server = server_type()
    kinds: t.Dict[str, int] = {}
    for module in _GENERATED_METHODS:
        try:
            kind = type(get_method(module)).__name__
        except TypeError:
            continue

        server.add(module, returning(None))
        kinds[kind] = kinds.get(kind, 0) + 1

    assert kinds['Query'] > 200
    assert kinds['Procedure'] > 100
    assert kinds['Subscription'] >= 2


def test_parameters_with_unresolved_references() -> None:
    parser = ParamsParser(models.ToolsOzoneModerationQueryStatuses.ServerParams)
    params: t.Any = parser.parse('reviewState=tools.ozone.moderation.defs%23reviewOpen&limit=5', 1000)

    assert params.review_state == 'tools.ozone.moderation.defs#reviewOpen'
    assert params.limit == 5
