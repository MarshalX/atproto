"""Lock shared by processes. A lease that is not renewed expires, so a crashed holder blocks nobody for long."""

import asyncio
import contextlib
import functools
import random
import secrets
import threading
import time
import typing as t

import anyio
import typing_extensions as te
from atproto_core._effects import Flow, Sleep, call, run_flow, run_flow_async

from atproto_oauth.exceptions import OAuthError

DEFAULT_LEASE: t.Final = 30.0
DEFAULT_LOCK_TIMEOUT: t.Final = 60.0

_RENEWALS_PER_LEASE: t.Final = 3
_MIN_POLL_DELAY: t.Final = 0.05
_MAX_POLL_DELAY: t.Final = 0.15
_RELEASE_TIMEOUT: t.Final = 5.0


class Leases(te.Protocol):
    """Storage of leases. Every method is atomic and tells whether the owner holds the lease."""

    def acquire(self, key: str, owner: str, seconds: float) -> bool: ...

    def renew(self, key: str, owner: str, seconds: float) -> bool: ...

    def release(self, key: str, owner: str) -> bool: ...


class AsyncLeases(te.Protocol):
    """Asynchronous counterpart of :class:`Leases`."""

    async def acquire(self, key: str, owner: str, seconds: float) -> bool: ...

    async def renew(self, key: str, owner: str, seconds: float) -> bool: ...

    async def release(self, key: str, owner: str) -> bool: ...


def _acquire_flow(
    leases: t.Union[Leases, AsyncLeases],
    release: t.Callable[[], t.Any],
    key: str,
    owner: str,
    seconds: float,
    timeout: float,
) -> Flow[None]:
    deadline = time.monotonic() + timeout
    try:
        while not (yield call(leases.acquire, key, owner, seconds)):
            if time.monotonic() > deadline:
                raise OAuthError('Timed out waiting for another process to release the session')

            yield Sleep(random.uniform(_MIN_POLL_DELAY, _MAX_POLL_DELAY))  # noqa: S311
    except BaseException:
        # the lease may have been granted although the answer did not arrive
        yield call(release)
        raise


def _release_quietly(leases: Leases, key: str, owner: str) -> None:
    """Release a lease. One that can not be released expires."""
    with contextlib.suppress(Exception):
        leases.release(key, owner)


async def _release_quietly_async(leases: AsyncLeases, key: str, owner: str) -> None:
    """Release a lease, also in a cancelled scope, where any other request would be cancelled at once."""
    with anyio.move_on_after(_RELEASE_TIMEOUT, shield=True), contextlib.suppress(Exception):
        await leases.release(key, owner)


def _try_renew(leases: Leases, key: str, owner: str, seconds: float) -> bool:
    """Renew a lease unless it was lost. After an error there is time for another attempt before it expires."""
    with contextlib.suppress(Exception):
        return leases.renew(key, owner, seconds)

    return True


async def _try_renew_async(leases: AsyncLeases, key: str, owner: str, seconds: float) -> bool:
    with contextlib.suppress(Exception):
        return await leases.renew(key, owner, seconds)

    return True


def _renew_until(released: threading.Event, leases: Leases, key: str, owner: str, seconds: float) -> None:
    while not released.wait(seconds / _RENEWALS_PER_LEASE):
        if not _try_renew(leases, key, owner, seconds):
            return


async def _renew_forever(leases: AsyncLeases, key: str, owner: str, seconds: float) -> None:
    while True:
        await asyncio.sleep(seconds / _RENEWALS_PER_LEASE)
        if not await _try_renew_async(leases, key, owner, seconds):
            return


@contextlib.contextmanager
def hold_lease(leases: Leases, key: str, seconds: float, max_wait: float) -> t.Generator[None, None, None]:
    """Hold the lease of a key, renewing it in a thread.

    Raises:
        :class:`atproto_oauth.exceptions.OAuthError`: Others held the lease until the timeout.
    """
    owner = secrets.token_hex(16)
    release = functools.partial(_release_quietly, leases, key, owner)
    run_flow(_acquire_flow(leases, release, key, owner, seconds, max_wait))

    released = threading.Event()
    renewal = threading.Thread(target=_renew_until, args=(released, leases, key, owner, seconds), daemon=True)
    try:
        renewal.start()
        yield
    finally:
        released.set()
        if renewal.ident is not None:
            renewal.join()

        release()


@contextlib.asynccontextmanager
async def hold_lease_async(
    leases: AsyncLeases, key: str, seconds: float, max_wait: float
) -> t.AsyncGenerator[None, None]:
    """Hold the lease of a key, renewing it in a task.

    Raises:
        :class:`atproto_oauth.exceptions.OAuthError`: Others held the lease until the timeout.
    """
    owner = secrets.token_hex(16)
    release = functools.partial(_release_quietly_async, leases, key, owner)
    await run_flow_async(_acquire_flow(leases, release, key, owner, seconds, max_wait))

    renewal = asyncio.ensure_future(_renew_forever(leases, key, owner, seconds))
    try:
        yield
    finally:
        renewal.cancel()
        await release()
