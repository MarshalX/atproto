"""Servers for development."""

import asyncio
import importlib
import typing as t

_NO_SERVER: t.Final = 'No {kind} server is installed. Run: pip install {package}'


def run_asgi(app: t.Callable[..., t.Any], host: str, port: int) -> None:
    """Serve an ASGI application with ``uvicorn`` or ``hypercorn``.

    Raises:
        :class:`RuntimeError`: Neither is installed.
    """
    uvicorn = _find_module('uvicorn')
    if uvicorn is not None:
        uvicorn.run(app, host=host, port=port)
        return

    hypercorn = _find_module('hypercorn')
    if hypercorn is None:
        raise RuntimeError(_NO_SERVER.format(kind='ASGI', package='uvicorn'))

    config = importlib.import_module('hypercorn.config').Config()
    config.bind = [f'{host}:{port}']
    asyncio.run(importlib.import_module('hypercorn.asyncio').serve(app, config))


def run_wsgi(app: t.Callable[..., t.Any], host: str, port: int) -> None:
    """Serve a WSGI application with ``waitress`` or ``werkzeug``.

    Raises:
        :class:`RuntimeError`: Neither is installed.
    """
    waitress = _find_module('waitress')
    if waitress is not None:
        waitress.serve(app, host=host, port=port)
        return

    if _find_module('werkzeug') is None:
        raise RuntimeError(_NO_SERVER.format(kind='WSGI', package='waitress'))

    importlib.import_module('werkzeug.serving').run_simple(host, port, app, threaded=True)


def _find_module(name: str) -> t.Any:
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError:
        return None
