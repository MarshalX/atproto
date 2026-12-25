import functools
import inspect
import typing as t


def is_async_callable(function: t.Callable[..., object]) -> bool:
    """Tell whether calling the function gives a coroutine."""
    while isinstance(function, functools.partial):
        function = function.func

    call_method = inspect.getattr_static(type(function), '__call__', None)
    return inspect.iscoroutinefunction(function) or inspect.iscoroutinefunction(call_method)
