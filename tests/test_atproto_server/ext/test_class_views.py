"""Guards on methods of classes, in the way that each framework writes them."""

import inspect
import itertools
import typing as t

import httpx
import pytest

from tests.test_atproto_server.conformance.app import DID, AsyncTokenAuth, TokenAuth
from tests.test_atproto_server.conformance.harness import serve_asgi, serve_wsgi
from tests.test_atproto_server.ext.helpers import CREDENTIALS

_numbers = itertools.count()


class _Owner:
    prefix = 'mine'


def _create_flask() -> t.Any:
    from atproto_server.ext.flask import require_auth
    from flask import Flask
    from flask.views import MethodView

    class Notes(_Owner, MethodView):
        @require_auth(TokenAuth())
        def get(self, user: str, number: int) -> str:
            return f'{self.prefix} {user} {number}'

        @require_auth(TokenAuth())
        async def post(self, user: str, number: int) -> str:
            return f'{self.prefix} {user} {number}'

    app = Flask(__name__)
    app.add_url_rule('/notes/<int:number>', view_func=Notes.as_view('notes'))
    return app


def _create_bottle() -> t.Any:
    from atproto_server.ext.bottle import require_auth
    from bottle import Bottle

    class Notes(_Owner):
        @require_auth(TokenAuth())
        def show(self, user: str, number: int) -> str:
            return f'{self.prefix} {user} {number}'

    app = Bottle()
    app.route('/notes/<number:int>', ['GET', 'POST'], Notes().show)
    return app


def _create_pyramid(kind: str) -> t.Any:
    from atproto_server.ext.pyramid import require_auth
    from pyramid.config import Configurator
    from pyramid.response import Response

    class Notes(_Owner):
        def __init__(self, request: t.Any) -> None:
            self.request = request

        @require_auth(TokenAuth())
        def show(self, user: str) -> t.Any:
            return Response(f'{self.prefix} {user} {self.request.matchdict["number"]}')

    @require_auth(TokenAuth())
    def show_with_context(context: t.Any, request: t.Any, user: str) -> t.Any:
        assert context is request.context
        return Response(f'mine {user} {request.matchdict["number"]}')

    config = Configurator()
    config.add_route('notes', '/notes/{number}')
    if kind == 'class':
        config.add_view(Notes, attr='show', route_name='notes')
    else:
        config.add_view(show_with_context, route_name='notes')
    return config.make_wsgi_app()


def _create_starlette() -> t.Any:
    from atproto_server.ext.starlette import require_auth
    from starlette.applications import Starlette
    from starlette.endpoints import HTTPEndpoint
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.routing import Route

    class Notes(_Owner, HTTPEndpoint):
        @require_auth(AsyncTokenAuth())
        async def get(self, request: Request, user: str) -> Response:
            return Response(f'{self.prefix} {user} {request.path_params["number"]}')

        post = get

    return Starlette(routes=[Route('/notes/{number}', Notes)])


def _create_quart() -> t.Any:
    from atproto_server.ext.quart import require_auth
    from quart import Quart
    from quart.views import MethodView

    class Notes(_Owner, MethodView):
        @require_auth(AsyncTokenAuth())
        async def get(self, user: str, number: int) -> str:
            return f'{self.prefix} {user} {number}'

        post = get

    app = Quart(__name__)
    app.add_url_rule('/notes/<int:number>', view_func=Notes.as_view('notes'))
    return app


def _create_blacksheep() -> t.Any:
    from atproto_server.ext.blacksheep import require_auth
    from blacksheep import Application, Request, Response, Router, text
    from blacksheep.server.controllers import Controller
    from blacksheep.server.routing import RoutesRegistry

    app = Application(router=Router())
    app.controllers_router = RoutesRegistry()

    class Notes(_Owner, Controller):
        @app.controllers_router.get('/notes/{number}')
        @require_auth(AsyncTokenAuth())
        async def show(self, request: Request, user: str, number: int) -> Response:
            return text(f'{self.prefix} {user} {number}')

        @app.controllers_router.post('/notes/{number}')
        @require_auth(AsyncTokenAuth())
        async def save(self, request: Request, user: str, number: int) -> Response:
            return text(f'{self.prefix} {user} {number}')

    return app


def _create_sanic() -> t.Any:
    from atproto_server.ext.sanic import require_auth
    from sanic import HTTPResponse, Request, Sanic
    from sanic.response import text
    from sanic.views import HTTPMethodView

    class Notes(_Owner, HTTPMethodView):
        @require_auth(AsyncTokenAuth())
        async def get(self, request: Request, user: str, number: int) -> HTTPResponse:
            return text(f'{self.prefix} {user} {number}')

        post = get

    Sanic.test_mode = True
    app: t.Any = Sanic(f'classes{next(_numbers)}', configure_logging=False)
    app.add_route(Notes.as_view(), '/notes/<number:int>')
    return app


_APPLICATIONS: t.Final[t.Dict[str, t.Tuple[t.Any, t.Callable[[], t.Any]]]] = {
    'flask': (serve_wsgi, _create_flask),
    'bottle': (serve_wsgi, _create_bottle),
    'pyramid-class': (serve_wsgi, lambda: _create_pyramid('class')),
    'pyramid-context': (serve_wsgi, lambda: _create_pyramid('context')),
    'starlette': (serve_asgi, _create_starlette),
    'quart': (serve_asgi, _create_quart),
    'blacksheep': (serve_asgi, _create_blacksheep),
    'sanic': (serve_asgi, _create_sanic),
}


@pytest.mark.parametrize('name', _APPLICATIONS)
def test_guarded_method_of_a_class(name: str) -> None:
    pytest.importorskip(name.partition('-')[0])
    serve, create_app = _APPLICATIONS[name]
    with serve(create_app()) as url, httpx.Client(base_url=url) as client:
        for method in ('GET', 'POST'):
            accepted = client.request(method, '/notes/7', headers=CREDENTIALS)
            assert (accepted.status_code, accepted.text) == (200, f'mine {DID} 7')
            assert client.request(method, '/notes/7').status_code == 401


@pytest.mark.parametrize('name', ['flask', 'quart'])
def test_guard_refuses_a_whole_class(name: str) -> None:
    views = pytest.importorskip(f'{name}.views')
    adapter = pytest.importorskip(f'atproto_server.ext.{name}')

    parameters = inspect.signature(views.MethodView.as_view('plain')).parameters
    if 'args' in parameters:
        pytest.skip('Views of this version pass the credentials on')

    class Notes(views.MethodView):
        decorators: t.ClassVar = [adapter.require_auth(TokenAuth())]

        def get(self, user: str) -> str:
            return user

    with pytest.raises(TypeError, match='decorate its methods'):
        t.cast('t.Any', Notes).as_view('notes')


def _show_with_request_only(request: object) -> None: ...


def _show_with_anything(*args: object) -> None: ...


def test_pyramid_guard_refuses_a_class_and_other_arguments() -> None:
    pytest.importorskip('pyramid')
    from atproto_server.ext.pyramid import require_auth

    guard: t.Any = require_auth(TokenAuth())
    for view in (_Owner, _show_with_request_only, _show_with_anything):
        with pytest.raises(TypeError, match='View must take'):
            guard(view)


@pytest.mark.parametrize('name', ['starlette', 'sanic', 'blacksheep'])
def test_guard_refuses_what_is_not_asynchronous(name: str) -> None:
    pytest.importorskip(name)
    guard = pytest.importorskip(f'atproto_server.ext.{name}').require_auth(TokenAuth())
    with pytest.raises(TypeError, match='asynchronous'):
        guard(_Owner)
