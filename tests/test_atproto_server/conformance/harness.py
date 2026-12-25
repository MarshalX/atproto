"""How an adapter joins the conformance suite.

Add one module to ``harnesses/`` with a subclass of :class:`Harness`. It is found by itself::

    class FlaskHarness(Harness):
        name = 'flask'
        is_async = False
        requires = ('flask',)
        features = frozenset({Feature.HTTP, Feature.MOUNT, Feature.CHUNKED_REQUEST, Feature.STREAMED_RESPONSE})

        def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
            from atproto_server.ext.flask import mount_xrpc
            from flask import Flask

            app = Flask(__name__)
            mount_xrpc(app, server)
            return serve_wsgi(app, mount)

The rules:

- :meth:`Harness.serve` runs the framework on a real port of the loopback interface, as the cases send broken
  requests and disconnect. :func:`serve_asgi` and :func:`serve_wsgi` do it for any application of these kinds.
- ``server`` is :class:`AsyncXrpcServer` when ``is_async`` is true and :class:`XrpcServer` otherwise. An adapter that
  supports both needs two harnesses.
- Import the framework inside of ``serve``. Its cases are skipped where a module from ``requires`` is not installed.
- Leave out a feature only when the framework cannot have it, and say why next to ``features``.
"""

import abc
import contextlib
import enum
import importlib
import logging
import pkgutil
import socket
import sys
import threading
import time
import typing as t

from atproto_server import AsyncXrpcServer, XrpcServer

AnyServer = t.Union[XrpcServer, AsyncXrpcServer]
Application = t.Callable[..., t.Any]

#: What the guard of ``GET /me`` gets as ``lxm``.
ROUTE_LXM: t.Final = 'com.example.me'

_START_TIMEOUT: t.Final = 10.0

# the last uvicorn for Python 3.9 has no backpressure in the newer implementation
_UVICORN_WEBSOCKETS: t.Final = 'websockets-sansio' if sys.version_info >= (3, 10) else 'websockets'


class Feature(enum.Enum):
    """What cases of the suite need from a framework."""

    #: Queries, procedures and extra HTTP routes. Every framework but a bare WebSocket server has it.
    HTTP = enum.auto()
    #: The whole application can live under a path prefix.
    MOUNT = enum.auto()
    #: A request body may come without Content-Length.
    CHUNKED_REQUEST = enum.auto()
    #: A handler gets the first part of a body before the client sends the rest.
    STREAMED_REQUEST = enum.auto()
    #: The client gets the first part of a response before the handler makes the next one.
    STREAMED_RESPONSE = enum.auto()
    #: A handler that waits is cancelled when the client disconnects.
    CANCELLATION = enum.auto()
    #: The server learns that serving ends, so lifespans finish.
    SHUTDOWN = enum.auto()
    #: The adapter authenticates callers of ordinary routes. The harness has :meth:`Harness.serve_with_route`.
    ROUTE_AUTH = enum.auto()
    #: A response without a body has no ``Content-Type``.
    UNTYPED_RESPONSE = enum.auto()
    #: The framework keeps a body that the application reads before the server does. Needs ``ROUTE_AUTH``.
    EARLY_READ = enum.auto()
    #: Subscriptions.
    WEBSOCKET = enum.auto()
    #: A refused WebSocket handshake carries the HTTP status and the JSON error.
    WEBSOCKET_REFUSAL = enum.auto()


#: WSGI has no WebSocket and does not signal a disconnect or the end of serving. A read may wait for a whole block.
WSGI_FEATURES: t.Final = frozenset({Feature.HTTP, Feature.MOUNT, Feature.CHUNKED_REQUEST, Feature.STREAMED_RESPONSE})

_CaseT = t.TypeVar('_CaseT', bound=t.Callable[..., None])


def needs(*features: Feature) -> t.Callable[[_CaseT], _CaseT]:
    """Run a case only with harnesses that have the features."""

    def decorator(case: _CaseT) -> _CaseT:
        vars(case)['needed_features'] = features
        return case

    return decorator


class Harness(abc.ABC):
    """Runs a server inside of a framework.

    Attributes:
        name: Name in the ids of the cases.
        is_async: Whether the adapter takes :class:`AsyncXrpcServer`.
        features: What the framework supports. Cases that need more do not run.
        requires: Modules that have to be installed.
    """

    name: t.ClassVar[str]
    is_async: t.ClassVar[bool]
    features: t.ClassVar[t.FrozenSet[Feature]]
    requires: t.ClassVar[t.Tuple[str, ...]] = ()

    @abc.abstractmethod
    def serve(self, server: AnyServer, mount: str) -> t.ContextManager[str]:
        """Serve until the context ends.

        Args:
            server: Server to mount into an application of the framework.
            mount: Path prefix for the whole application, such as ``/api``. Empty for the root. Only given together
                with :attr:`Feature.MOUNT`.

        Returns:
            Context manager with the URL of the root without the prefix, such as ``http://127.0.0.1:1234``.
        """

    def serve_with_route(self, server: AnyServer, auth: t.Any, events: t.List[str]) -> t.ContextManager[str]:
        """Serve an application that has more than XRPC. Needed for :attr:`Feature.ROUTE_AUTH`.

        Besides ``mount_xrpc(app, server)`` it has:

        - ``GET /me`` guarded by ``auth`` and :data:`ROUTE_LXM` in the style of the adapter, which answers with the
          credentials as text;
        - ``GET /open``, which answers with the text ``open``;
        - with :attr:`Feature.SHUTDOWN`, its own hooks that add ``app started`` and ``app stopped`` to ``events``;
        - with :attr:`Feature.EARLY_READ`, a hook or middleware that reads the whole body of every request.

        Args:
            server: Server to mount.
            auth: :class:`Auth` or :class:`AsyncAuth` whose credentials are :obj:`str`.
            events: What the application did.
        """
        raise NotImplementedError


def find_harnesses() -> t.List[Harness]:
    """Create every harness that the modules of ``harnesses/`` define."""
    from tests.test_atproto_server.conformance import harnesses

    for module in pkgutil.iter_modules(harnesses.__path__):
        importlib.import_module(f'{harnesses.__name__}.{module.name}')

    return sorted((harness() for harness in _iter_named_subclasses(Harness)), key=lambda harness: harness.name)


def _iter_named_subclasses(base: t.Type[Harness]) -> t.Iterator[t.Type[Harness]]:
    for harness in base.__subclasses__():
        if 'name' in vars(harness):
            yield harness

        yield from _iter_named_subclasses(harness)


@contextlib.contextmanager
def serve_asgi(app: Application, mount: str = '') -> t.Generator[str, None, None]:
    """Serve an ASGI application with ``uvicorn``, under a path prefix if there is one."""
    import uvicorn

    config = uvicorn.Config(
        _mount_asgi(app, mount) if mount else app,
        host='127.0.0.1',
        port=0,
        http='h11',
        ws=_UVICORN_WEBSOCKETS,
        log_config=None,
        timeout_graceful_shutdown=1,
    )
    logging.getLogger('uvicorn').setLevel(logging.CRITICAL)
    server = uvicorn.Server(config)
    listener = socket.create_server(('127.0.0.1', 0))

    with _running(server.run, sockets=[listener]) as thread:
        wait_until(lambda: server.started or not thread.is_alive())
        try:
            yield f'http://127.0.0.1:{listener.getsockname()[1]}'
        finally:
            server.should_exit = True


@contextlib.contextmanager
def serve_wsgi(app: Application, mount: str = '') -> t.Generator[str, None, None]:
    """Serve a WSGI application with the threaded server of ``werkzeug``, under a path prefix if there is one."""
    from werkzeug.serving import make_server

    logging.getLogger('werkzeug').setLevel(logging.CRITICAL)
    app = _close_when_dropped(_mount_wsgi(app, mount) if mount else app)
    server = make_server('127.0.0.1', 0, app, threaded=True)

    with _running(server.serve_forever):
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()


def _close_when_dropped(app: Application) -> Application:
    """Close responses when werkzeug drops them, as it does not close the response of a connection that is reset."""

    def wrapped(environ: t.Dict[str, t.Any], start_response: t.Any) -> t.Iterator[bytes]:
        response = app(environ, start_response)
        try:
            yield from response
        finally:
            close = getattr(response, 'close', None)
            if close is not None:
                close()

    return wrapped


def _mount_asgi(app: Application, mount: str) -> Application:
    async def outer(scope: t.Dict[str, t.Any], receive: t.Any, send: t.Any) -> None:
        if scope['type'] != 'lifespan':
            assert scope['path'].startswith(mount)
            scope = {**scope, 'root_path': mount}

        await app(scope, receive, send)

    return outer


def _mount_wsgi(app: Application, mount: str) -> Application:
    def outer(environ: t.Dict[str, t.Any], start_response: t.Any) -> t.Any:
        assert environ['PATH_INFO'].startswith(mount)
        path = environ['PATH_INFO'][len(mount) :]
        return app({**environ, 'SCRIPT_NAME': mount, 'PATH_INFO': path}, start_response)

    return outer


@contextlib.contextmanager
def _running(target: t.Callable[..., t.Any], **kwargs: t.Any) -> t.Generator[threading.Thread, None, None]:
    thread = threading.Thread(target=target, kwargs=kwargs, daemon=True)
    thread.start()
    try:
        yield thread
    finally:
        thread.join(_START_TIMEOUT)


def wait_until(is_ready: t.Callable[[], bool]) -> None:
    """Wait for something that happens in another thread."""
    deadline = time.monotonic() + _START_TIMEOUT
    while not is_ready():
        if time.monotonic() > deadline:
            raise TimeoutError('Nothing happened in time')
        time.sleep(0.005)
