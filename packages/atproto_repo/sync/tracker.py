import asyncio
import contextlib
import threading
import typing as t

from atproto_core._effects import run_flow, run_flow_async
from atproto_core._safe_http import AsyncHttpClient, HttpClient
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache
from atproto_identity.resolver import AsyncIdResolver, IdResolver

from atproto_repo.sync._flows import OnUnknown, TrackerFlows, WaitingFor
from atproto_repo.sync._messages import Info, SubscribeReposEvent, get_did
from atproto_repo.sync._threaded import to_async_store
from atproto_repo.sync.events import RepoEvent
from atproto_repo.sync.state import AsyncSyncStateStore, MemorySyncState, Reason, SyncStateStore
from atproto_repo.sync.stats import TrackerStats
from atproto_repo.verify import Policy

if t.TYPE_CHECKING:
    import httpx

DEFAULT_MAX_REPO_SIZE: t.Final = 128 * 1024 * 1024
DEFAULT_MAX_QUEUE_SIZE: t.Final = 8 * 1024 * 1024
DEFAULT_MAX_PER_HOST: t.Final = 2
DEFAULT_FETCH_TIMEOUT: t.Final = 120.0


class RepoTracker:
    """Follows repositories: turns events of `com.atproto.sync.subscribeRepos` into verified changes of records.

    The state advances when the block that handles the changes ends without an exception. An event of the same
    repository waits for the block, so do not track one inside of it. Events of one repository must come in order.

    Example:
        >>> tracker = RepoTracker(SQLiteSyncState('sync.db'))
        >>> with tracker.track(event) as changes:
        ...     for change in changes:
        ...         print(change)

        A repository with a gap yields nothing until it is synchronized. Do it regularly, from other threads
        if events must not wait:

        >>> for did in tracker.get_due():
        ...     with tracker.synchronize(did) as changes:
        ...         for change in changes:
        ...             print(change)

    Args:
        state: Storage of the state. In memory by default, which starts over after a restart.
        resolver: Resolver of the signing keys and hosts. It must have a cache: every event needs a key.
        policy: `lenient` also applies commits of old servers, which cannot be checked against the previous state.
            :attr:`stats` counts them.
        on_unknown: What to do with a repository seen for the first time: `follow` it from the event on, or `backfill`
            it, which yields nothing until it is synchronized. The records from before the first event of a followed
            repository are not known, so they come as created when a gap makes the tracker fetch all of it.
        max_repo_size: Limit of the size of a fetched repository in bytes. Reading one takes about 4 times its size in
            memory, and a hostile one up to 10 times. 128 MB are some 200,000 records. The accounts that post the most
            have more, and need a higher limit.
        max_queue_size: Limit of the size of the events of one repository that wait for it to be fetched, or for its
            signing key, in bytes.
        max_per_host: Number of repositories to fetch from one host at a time.
        fetch_timeout: Seconds one repository may take to download.
        transport: Transport of the underlying ``httpx.Client``.
        allow_http: Also fetch from hosts without TLS and from the local machine. For development.
        allow_private_network: Also fetch from hosts of a private network.
    """

    def __init__(
        self,
        state: t.Optional[SyncStateStore] = None,
        resolver: t.Optional[IdResolver] = None,
        *,
        policy: Policy = 'strict',
        on_unknown: OnUnknown = 'follow',
        max_repo_size: int = DEFAULT_MAX_REPO_SIZE,
        max_queue_size: int = DEFAULT_MAX_QUEUE_SIZE,
        max_per_host: int = DEFAULT_MAX_PER_HOST,
        fetch_timeout: float = DEFAULT_FETCH_TIMEOUT,
        transport: t.Optional['httpx.BaseTransport'] = None,
        allow_http: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        self._on_unknown: OnUnknown = on_unknown
        self._state = MemorySyncState() if state is None else state
        self._http = HttpClient(
            transport,
            timeout=fetch_timeout,
            max_response_size=max_repo_size,
            allow_http=allow_http,
            allow_private_network=allow_private_network,
        )
        self._flows = TrackerFlows(
            self._state,
            resolver or IdResolver(cache=DidInMemoryCache()),
            self._http,
            threading.Lock,
            policy,
            on_unknown,
            max_queue_size,
            max_per_host,
        )

    @property
    def on_unknown(self) -> OnUnknown:
        """Get what to do with unknown repositories."""
        return self._on_unknown

    @property
    def stats(self) -> TrackerStats:
        """Get the counters."""
        return self._flows.stats

    @property
    def state(self) -> SyncStateStore:
        """Get the storage of the state."""
        return self._state

    @contextlib.contextmanager
    def track(self, event: SubscribeReposEvent) -> t.Generator[t.Sequence[RepoEvent], None, None]:
        """Verify an event and get its changes, to handle in the block.

        Note:
            An event that fails verification has no changes: it is logged, counted in :attr:`stats`, and its
            repository is fetched if it may have a gap.
        """
        if isinstance(event, Info):
            yield []
            return

        did = get_did(event)
        run_flow(self._flows.lock_flow(did))
        try:
            changes = run_flow(self._flows.track_flow(event))
            yield changes.events
            run_flow(self._flows.save_flow(changes))
        finally:
            self._flows.unlock(did)

    def add(self, did: str) -> None:
        """Make a repository due that is not known yet, so that it is fetched before its first event comes."""
        run_flow(self._flows.lock_flow(did))
        try:
            run_flow(self._flows.add_flow(did))
        finally:
            self._flows.unlock(did)

    def get_due(self, limit: int = 100, *, waiting_for: t.Optional[WaitingFor] = None) -> t.List[str]:
        """Get DIDs of repositories to synchronize now.

        Args:
            limit: Number of DIDs to get.
            waiting_for: Only those whose events wait for the signing `key`, or only those to `download`.
        """
        return run_flow(self._flows.get_due_flow(limit, waiting_for))

    def count_waiting(self) -> t.Dict[Reason, int]:
        """Count the repositories that are not synchronized, by reason. Inactive accounts are left out."""
        return run_flow(self._flows.count_waiting_flow())

    @contextlib.contextmanager
    def synchronize(self, did: str, *, download: bool = True) -> t.Generator[t.Sequence[RepoEvent], None, None]:
        """Fetch a repository from its host and get how it differs from the known state, to handle in the block.

        Events of the repository that arrive during the download are added to the changes. A failure has no changes:
        the repository becomes due again later. An unknown repository is followed from then on.

        Args:
            did: DID of the account.
            download: False to only look up the signing key that events wait for. If the repository has to be fetched
                anyway, it becomes due for that.
        """
        if not self._start_fetch(did, download):
            yield []
            return

        result = run_flow(self._flows.fetch_flow(did, download))
        try:
            changes = run_flow(self._flows.synchronize_flow(did, result))
            yield changes.events
            run_flow(self._flows.save_flow(changes))
        finally:
            self._flows.end_fetch(did)
            self._flows.unlock(did)

    def _start_fetch(self, did: str, download: bool) -> bool:
        run_flow(self._flows.lock_flow(did))
        try:
            return run_flow(self._flows.start_fetch_flow(did, download))
        finally:
            self._flows.unlock(did)

    def close(self) -> None:
        """Close the connections to hosts. The storage and the resolver stay open."""
        self._http.close()


class AsyncRepoTracker:
    """Asynchronous counterpart of :class:`RepoTracker`, with the same arguments.

    Example:
        >>> tracker = AsyncRepoTracker(SQLiteSyncState('sync.db'))
        >>> async with tracker.track(event) as changes:
        ...     for change in changes:
        ...         print(change)

    Args:
        state: Storage of the state. One that is not asynchronous is used in threads.
        resolver: See :class:`RepoTracker`.
        policy: See :class:`RepoTracker`.
        on_unknown: See :class:`RepoTracker`.
        max_repo_size: See :class:`RepoTracker`.
        max_queue_size: See :class:`RepoTracker`.
        max_per_host: See :class:`RepoTracker`.
        fetch_timeout: See :class:`RepoTracker`.
        transport: Transport of the underlying ``httpx.AsyncClient``.
        allow_http: See :class:`RepoTracker`.
        allow_private_network: See :class:`RepoTracker`.
    """

    def __init__(
        self,
        state: t.Optional[t.Union[SyncStateStore, AsyncSyncStateStore]] = None,
        resolver: t.Optional[AsyncIdResolver] = None,
        *,
        policy: Policy = 'strict',
        on_unknown: OnUnknown = 'follow',
        max_repo_size: int = DEFAULT_MAX_REPO_SIZE,
        max_queue_size: int = DEFAULT_MAX_QUEUE_SIZE,
        max_per_host: int = DEFAULT_MAX_PER_HOST,
        fetch_timeout: float = DEFAULT_FETCH_TIMEOUT,
        transport: t.Optional['httpx.AsyncBaseTransport'] = None,
        allow_http: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        self._on_unknown: OnUnknown = on_unknown
        self._state = MemorySyncState() if state is None else state
        self._http = AsyncHttpClient(
            transport,
            timeout=fetch_timeout,
            max_response_size=max_repo_size,
            allow_http=allow_http,
            allow_private_network=allow_private_network,
        )
        self._flows = TrackerFlows(
            to_async_store(self._state),
            resolver or AsyncIdResolver(cache=AsyncDidInMemoryCache()),
            self._http,
            asyncio.Lock,
            policy,
            on_unknown,
            max_queue_size,
            max_per_host,
        )

    @property
    def on_unknown(self) -> OnUnknown:
        """Get what to do with unknown repositories."""
        return self._on_unknown

    @property
    def stats(self) -> TrackerStats:
        """Get the counters."""
        return self._flows.stats

    @property
    def state(self) -> t.Union[SyncStateStore, AsyncSyncStateStore]:
        """Get the storage of the state."""
        return self._state

    @contextlib.asynccontextmanager
    async def track(self, event: SubscribeReposEvent) -> t.AsyncGenerator[t.Sequence[RepoEvent], None]:
        """Verify an event and get its changes, to handle in the block. See :meth:`RepoTracker.track`."""
        if isinstance(event, Info):
            yield []
            return

        did = get_did(event)
        await run_flow_async(self._flows.lock_flow(did))
        try:
            changes = await run_flow_async(self._flows.track_flow(event))
            yield changes.events
            await run_flow_async(self._flows.save_flow(changes))
        finally:
            self._flows.unlock(did)

    async def add(self, did: str) -> None:
        """Make a repository due that is not known yet. See :meth:`RepoTracker.add`."""
        await run_flow_async(self._flows.lock_flow(did))
        try:
            await run_flow_async(self._flows.add_flow(did))
        finally:
            self._flows.unlock(did)

    async def get_due(self, limit: int = 100, *, waiting_for: t.Optional[WaitingFor] = None) -> t.List[str]:
        """Get DIDs of repositories to synchronize now. See :meth:`RepoTracker.get_due`."""
        return await run_flow_async(self._flows.get_due_flow(limit, waiting_for))

    async def count_waiting(self) -> t.Dict[Reason, int]:
        """Count the repositories that are not synchronized, by reason. See :meth:`RepoTracker.count_waiting`."""
        return await run_flow_async(self._flows.count_waiting_flow())

    @contextlib.asynccontextmanager
    async def synchronize(self, did: str, *, download: bool = True) -> t.AsyncGenerator[t.Sequence[RepoEvent], None]:
        """Fetch a repository and get how it differs from the known state. See :meth:`RepoTracker.synchronize`."""
        if not await self._start_fetch(did, download):
            yield []
            return

        result = await run_flow_async(self._flows.fetch_flow(did, download))
        try:
            changes = await run_flow_async(self._flows.synchronize_flow(did, result))
            yield changes.events
            await run_flow_async(self._flows.save_flow(changes))
        finally:
            self._flows.end_fetch(did)
            self._flows.unlock(did)

    async def _start_fetch(self, did: str, download: bool) -> bool:
        await run_flow_async(self._flows.lock_flow(did))
        try:
            return await run_flow_async(self._flows.start_fetch_flow(did, download))
        finally:
            self._flows.unlock(did)

    async def close(self) -> None:
        """Close the connections to hosts. The storage and the resolver stay open."""
        await self._http.close()
