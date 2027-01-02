import asyncio
import inspect
import time
import typing as t
from dataclasses import dataclass, field

T = t.TypeVar('T')


@dataclass(frozen=True)
class Call:
    """Request to call a function that does I/O. An awaitable result is awaited by the asynchronous runner."""

    func: t.Callable[..., t.Any]
    # arguments carry tokens and request bodies
    args: t.Tuple[t.Any, ...] = field(default=(), repr=False)
    kwargs: t.Dict[str, t.Any] = field(default_factory=dict, repr=False)
    # a blocking function would stall the event loop, so the asynchronous runner moves it to a thread
    blocking: bool = False


@dataclass(frozen=True)
class Sleep:
    seconds: float


YIELD: t.Final = Sleep(0)  #: Lets other tasks run in the middle of long work.


def call(func: t.Callable[..., t.Any], *args: t.Any, **kwargs: t.Any) -> Call:
    return Call(func, args, kwargs)


def call_blocking(func: t.Callable[..., t.Any], *args: t.Any, **kwargs: t.Any) -> Call:
    return Call(func, args, kwargs, blocking=True)


Effect = t.Union[Call, Sleep]
Flow = t.Generator[Effect, t.Any, T]


def refuse_stop_iteration(func: t.Callable[..., T], *args: t.Any, **kwargs: t.Any) -> T:
    """Call a function for a thread. Before Python 3.12 a future with :class:`StopIteration` never ends."""
    try:
        return func(*args, **kwargs)
    except StopIteration as e:
        raise RuntimeError('Function raised StopIteration') from e


async def run_in_thread(func: t.Callable[..., T], *args: t.Any, **kwargs: t.Any) -> T:
    """Run a blocking function without blocking the event loop."""
    return await asyncio.to_thread(refuse_stop_iteration, func, *args, **kwargs)


def perform(effect: Effect) -> t.Any:
    if isinstance(effect, Sleep):
        time.sleep(effect.seconds)
        return None

    result = effect.func(*effect.args, **effect.kwargs)
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise TypeError('Function must not be asynchronous: nothing awaits its result here')

    return result


async def perform_async(effect: Effect) -> t.Any:
    if isinstance(effect, Sleep):
        await asyncio.sleep(effect.seconds)
        return None

    if effect.blocking:
        return await run_in_thread(effect.func, *effect.args, **effect.kwargs)

    result = effect.func(*effect.args, **effect.kwargs)
    if inspect.isawaitable(result):
        return await result

    return result


def run_flow(flow: Flow[T]) -> T:
    """Run a flow to completion, doing its I/O synchronously."""
    try:
        effect = next(flow)
        while True:
            try:
                result = perform(effect)
            except BaseException as e:  # noqa: BLE001
                effect = flow.throw(e)
            else:
                effect = flow.send(result)
    except StopIteration as stop:
        value: T = stop.value
        return value


async def run_flow_async(flow: Flow[T]) -> T:
    """Run a flow to completion, doing its I/O asynchronously."""
    try:
        effect = next(flow)
        while True:
            try:
                result = await perform_async(effect)
            except BaseException as e:  # noqa: BLE001
                effect = flow.throw(e)
            else:
                effect = flow.send(result)
    except StopIteration as stop:
        value: T = stop.value
        return value
