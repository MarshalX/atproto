"""Calls of functions that the application gives."""

import functools
import inspect
import typing as t

from atproto_core._effects import Call, Flow, call


def is_async_callable(function: t.Callable[..., object]) -> bool:
    """Tell whether calling the function gives a coroutine or an asynchronous generator."""
    while isinstance(function, functools.partial):
        function = function.func

    candidates = (function, inspect.getattr_static(type(function), '__call__', None))
    return any(inspect.iscoroutinefunction(item) or inspect.isasyncgenfunction(item) for item in candidates)


def get_store_kind(store: object, memory_store: t.Type[object]) -> t.Optional[bool]:
    """Get ``is_async`` of :func:`call_application` for a store. One in memory needs no thread."""
    return True if isinstance(store, memory_store) else None


def call_application(
    function: t.Callable[..., t.Any],
    *arguments: t.Any,
    is_async: t.Optional[bool] = None,
    on_result: t.Optional[t.Callable[[t.Any], None]] = None,
) -> Flow[t.Any]:
    """Call a function of the application. One that is not asynchronous may block."""
    if is_async is None:
        is_async = is_async_callable(function)

    result = yield Call(function, arguments, blocking=not is_async)
    if inspect.isawaitable(result):
        result = yield call(lambda: result)
    if on_result is not None:
        on_result(result)

    return result
