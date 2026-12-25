"""Limits on the number of calls."""

import math
import time
import typing as t
from dataclasses import dataclass
from http import HTTPStatus

import typing_extensions as te
from atproto_core._effects import Call, Flow

from atproto_server._calls import call_application, is_async_callable
from atproto_server.client_address import get_address_group
from atproto_server.exceptions import RateLimitedError, XrpcServerError
from atproto_server.http import XrpcResponse
from atproto_server.middleware._base import CallMiddleware, NextCall, copy_error, get_caller_did, logger
from atproto_server.middleware.rate_limit_stores import MemoryRateLimitStore, RateLimitStore, Usage

if t.TYPE_CHECKING:
    from atproto_server.context import Context

StoreFailure: te.TypeAlias = te.Literal['allow', 'refuse']
GetKey: te.TypeAlias = t.Callable[['Context[t.Any]'], t.Union[t.Optional[str], t.Awaitable[t.Optional[str]]]]
GetPoints: te.TypeAlias = t.Callable[['Context[t.Any]'], t.Union[int, t.Awaitable[int]]]


@dataclass(frozen=True)
class Window:
    """Number of points that one key may spend in a period.

    Attributes:
        points: Number of points. A call costs one unless :class:`RateLimit` says otherwise.
        seconds: Length of the period. It starts with the first call.
    """

    points: int
    seconds: int

    def __post_init__(self) -> None:
        if self.points < 1 or self.seconds < 1:
            raise ValueError('Window needs at least one point and one second')


@dataclass(frozen=True)
class _Status:
    window: Window
    usage: Usage

    @property
    def remaining(self) -> int:
        return max(0, self.window.points - self.usage.used)

    @property
    def is_exceeded(self) -> bool:
        return self.usage.used > self.window.points

    def to_error(self) -> RateLimitedError:
        return RateLimitedError(
            limit=self.window.points,
            remaining=self.remaining,
            reset_at=math.ceil(time.time() + self.usage.resets_in),
            policy=f'{self.window.points};w={self.window.seconds}',
            retry_after=max(1, math.ceil(self.usage.resets_in)),
        )

    def add_headers(self, headers: t.MutableMapping[str, str]) -> None:
        """Describe this window, unless another limit of the same call is closer to its end."""
        other = headers.get('ratelimit-remaining', '')
        if other.isdecimal() and int(other) <= self.remaining:
            return

        described = self.to_error().headers
        headers.update({name: value for name, value in described.items() if name != 'retry-after'})


class RateLimit(CallMiddleware):
    """Refuses calls with 429 once a caller spends its points in any of the windows.

    One object counts all methods that it covers together. For a limit of a single method pass a new object as
    ``middleware=[RateLimit(...)]``. Unknown methods, the health check and extra HTTP routes are not counted.

    Args:
        windows: Limits that apply together.
        key: Who is counted. ``address`` runs before authentication and takes IPv6 addresses by their /64 network.
            ``did`` runs after it, and callers without a DID are counted by address. A function gets the context
            after authentication, and :obj:`None` from it means no limit.
        points: Price of a call, or a function that gets the context. A call for 0 is not counted.
        store: Where to count. In the memory of the process by default. Needs the next two arguments.
        name: Name of this limit in the store. Limits with the same name share their counters.
        on_store_failure: ``allow`` serves calls without a limit while the store fails, and ``refuse`` answers 503.
    """

    @t.overload
    def __init__(
        self, *windows: Window, key: t.Union[te.Literal['address', 'did'], GetKey], points: t.Union[int, GetPoints] = 1
    ) -> None: ...

    @t.overload
    def __init__(
        self,
        *windows: Window,
        key: t.Union[te.Literal['address', 'did'], GetKey],
        points: t.Union[int, GetPoints] = 1,
        store: RateLimitStore,
        name: str,
        on_store_failure: StoreFailure,
    ) -> None: ...

    def __init__(
        self,
        *windows: Window,
        key: t.Union[te.Literal['address', 'did'], GetKey],
        points: t.Union[int, GetPoints] = 1,
        store: t.Optional[RateLimitStore] = None,
        name: str = '',
        on_store_failure: t.Optional[StoreFailure] = None,
    ) -> None:
        if not windows:
            raise ValueError('Rate limit needs at least one window')
        if len({window.seconds for window in windows}) != len(windows):
            raise ValueError('Windows of a rate limit must have different lengths')
        if isinstance(points, int) and points < 1:
            raise ValueError('Call must cost at least one point')
        if key not in ('address', 'did') and not callable(key):
            raise ValueError("Key must be 'address', 'did' or a function")
        if store is not None and (not name or on_store_failure not in ('allow', 'refuse')):
            raise TypeError('Rate limit with its own store needs name and on_store_failure')

        self.is_after_auth = key != 'address'
        self._windows = windows
        self._periods = [window.seconds for window in windows]
        self._key = key
        self._points = points
        self._store: RateLimitStore = MemoryRateLimitStore() if store is None else store
        self._name = name
        self._on_store_failure = on_store_failure

    @property
    @te.override
    def needs_async(self) -> bool:
        functions = [item for item in (self._store.consume, self._key, self._points) if callable(item)]
        return any(map(is_async_callable, functions))

    @te.override
    def call_flow(self, ctx: 'Context[t.Any]', call_next: NextCall) -> Flow[XrpcResponse]:
        status = yield from self._consume_flow(ctx)
        if status is None:
            return (yield from call_next(ctx))
        if status.is_exceeded:
            raise status.to_error()

        try:
            response = yield from call_next(ctx)
        except XrpcServerError as e:
            error = copy_error(ctx, e)
            status.add_headers(error.headers)
            raise error from error.__cause__

        status.add_headers(response.headers)
        return response

    def _consume_flow(self, ctx: 'Context[t.Any]') -> Flow[t.Optional[_Status]]:
        key = yield from self._get_key_flow(ctx)
        points = self._points if isinstance(self._points, int) else (yield from call_application(self._points, ctx))
        if key is None or points < 1:
            return None

        arguments = (f'{self._name}:{key}', points, self._periods)
        try:
            usages: t.Sequence[Usage] = yield Call(self._store.consume, arguments, blocking=self._store.is_blocking)
        except Exception as e:
            if self._on_store_failure == 'refuse':
                raise XrpcServerError(
                    'Rate limits are not available',
                    error='NotEnoughResources',
                    status=HTTPStatus.SERVICE_UNAVAILABLE,
                ) from e

            logger.exception('Store of rate limits failed, so the call is not limited')
            return None

        statuses = [_Status(window, usage) for window, usage in zip(self._windows, usages)]
        return min(statuses, key=lambda status: (status.remaining, not status.is_exceeded, -status.usage.resets_in))

    def _get_key_flow(self, ctx: 'Context[t.Any]') -> Flow[t.Optional[str]]:
        if callable(self._key):
            key: t.Optional[str] = yield from call_application(self._key, ctx)
            return key

        did = get_caller_did(ctx) if self._key == 'did' else None
        return did or f'address:{get_address_group(ctx.request.client)}'
