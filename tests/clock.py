"""Time that passes only when a test says so or when everything waits for it."""

import asyncio
import selectors
import time
import typing as t

import pytest
import typing_extensions as te


class Clock:
    """Replaces ``time``, ``monotonic`` and ``sleep`` of :mod:`time`, and the clock of new event loops.

    A sleep moves the clock instead of waiting. An event loop with nothing to do moves it to its next timer.

    Locks, events, queues, sockets and ``datetime.now`` keep the real time, so an event loop with this clock
    must not wait for a socket or for a thread that it did not start itself.
    """

    def __init__(self) -> None:
        self._started_at = float(int(time.time()))
        self._elapsed = 0.0

    def time(self) -> float:
        return self._started_at + self._elapsed

    def monotonic(self) -> float:
        return 1000.0 + self._elapsed

    def advance(self, seconds: float) -> None:
        self._elapsed += seconds

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(time, 'time', self.time)
        monkeypatch.setattr(time, 'monotonic', self.monotonic)
        monkeypatch.setattr(time, 'sleep', self.advance)
        monkeypatch.setattr(asyncio.events, 'new_event_loop', lambda: _EventLoop(_Selector(self)))


class _Selector(selectors.DefaultSelector):
    def __init__(self, clock: Clock) -> None:
        super().__init__()
        self._clock = clock
        self.running_threads = 0

    @te.override
    def select(self, timeout: t.Optional[float] = None) -> t.List[t.Tuple[selectors.SelectorKey, int]]:
        if timeout is None or (timeout > 0 and self.running_threads):
            return super().select()

        ready = super().select(0)
        if not ready:
            self._clock.advance(max(timeout, 0))

        return ready


class _EventLoop(asyncio.SelectorEventLoop):
    def __init__(self, selector: _Selector) -> None:
        super().__init__(selector)
        self._clock_selector = selector

    @te.override
    def run_in_executor(self, executor: t.Any, func: t.Callable[..., t.Any], *args: t.Any) -> t.Any:
        future = super().run_in_executor(executor, func, *args)
        self._clock_selector.running_threads += 1
        future.add_done_callback(self._forget_thread)
        return future

    @te.override
    async def shutdown_default_executor(self, *args: t.Any) -> None:
        self._clock_selector.running_threads += 1
        try:
            await super().shutdown_default_executor(*args)
        finally:
            self._forget_thread()

    def _forget_thread(self, _: object = None) -> None:
        self._clock_selector.running_threads -= 1


def skip_time(seconds: float) -> None:
    """Move the clock of the running event loop, which may wait for sockets and threads, so that its timers end."""
    loop = asyncio.get_running_loop()
    get_time = loop.time
    setattr(loop, 'time', lambda: get_time() + seconds)  # noqa: B010
