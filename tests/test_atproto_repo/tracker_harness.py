"""Runs the same scenarios against the synchronous and the asynchronous tracker, without a network."""

import asyncio
import typing as t

import httpx
import typing_extensions as te
from atproto_identity.cache.in_memory_cache import AsyncDidInMemoryCache, DidInMemoryCache
from atproto_identity.did.resolver import AsyncDidResolver, DidResolver
from atproto_identity.exceptions import DidPlcResolverError
from atproto_identity.resolver import AsyncIdResolver, IdResolver
from atproto_repo.sync import AsyncRepoTracker, MemorySyncState, RepoEvent, RepoState, RepoTracker, TrackerStats

from .repo_builder import DID, SIGNING_KEY

PDS = 'https://pds.example.com'


def did_document(did: str, signing_key: str = SIGNING_KEY, pds: str = PDS) -> t.Dict[str, t.Any]:
    return {
        '@context': ['https://www.w3.org/ns/did/v1'],
        'id': did,
        'alsoKnownAs': ['at://alice.test'],
        'verificationMethod': [
            {
                'id': f'{did}#atproto',
                'type': 'Multikey',
                'controller': did,
                'publicKeyMultibase': signing_key[len('did:key:') :],
            }
        ],
        'service': [{'id': '#atproto_pds', 'type': 'AtprotoPersonalDataServer', 'serviceEndpoint': pds}],
    }


class HandlerError(Exception):
    pass


class World:
    """What the tracker sees: DID documents and hosts."""

    def __init__(self) -> None:
        self.documents: t.Dict[str, t.Optional[t.Dict[str, t.Any]]] = {DID: did_document(DID)}
        self.lookups: t.List[str] = []
        self.is_directory_down = False
        self.unavailable: t.Set[str] = set()  #: Accounts that the directory fails for.
        self.requests: t.List[httpx.Request] = []
        self.respond: t.Callable[[], httpx.Response] = lambda: httpx.Response(404, json={'error': 'RepoNotFound'})
        #: Events that arrive during the next downloads, one list for each.
        self.arrivals: t.List[t.List[t.Any]] = []
        #: Events that arrive during the next lookups of documents, one list for each.
        self.lookup_arrivals: t.List[t.List[t.Any]] = []
        #: Documents to serve first, one for each lookup.
        self.next_documents: t.List[t.Dict[str, t.Any]] = []

    def look_up(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        self.lookups.append(did)
        if self.is_directory_down or did in self.unavailable:
            raise DidPlcResolverError('503')

        return self.next_documents.pop(0) if self.next_documents else self.documents.get(did)

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.respond()

    def next_arrivals(self) -> t.List[t.Any]:
        return self.arrivals.pop(0) if self.arrivals else []


class _DidResolver(DidResolver):
    def __init__(self, world: World, track: t.Optional[t.Callable[[t.Any], t.Any]] = None) -> None:
        super().__init__(cache=DidInMemoryCache())
        self._world = world
        self._track = track

    @te.override
    def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        if self._track is not None and self._world.lookup_arrivals:
            for event in self._world.lookup_arrivals.pop(0):
                self._track(event)

        return self._world.look_up(did)


class _AsyncDidResolver(AsyncDidResolver):
    def __init__(self, world: World, track: t.Optional[t.Callable[[t.Any], t.Awaitable[t.Any]]] = None) -> None:
        super().__init__(cache=AsyncDidInMemoryCache())
        self._world = world
        self._track = track

    @te.override
    async def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        if self._track is not None and self._world.lookup_arrivals:
            for event in self._world.lookup_arrivals.pop(0):
                await self._track(event)

        return self._world.look_up(did)


class SyncDriver:
    def __init__(self, world: World, state: t.Any, **options: t.Any) -> None:
        def handle(request: httpx.Request) -> httpx.Response:
            for event in world.next_arrivals():
                self.track(event)

            return world.answer(request)

        resolver = IdResolver()
        resolver._did = _DidResolver(world, self.track)
        self.tracker = RepoTracker(state, resolver, transport=httpx.MockTransport(handle), **options)

    @property
    def stats(self) -> TrackerStats:
        return self.tracker.stats

    def track(self, event: t.Any, fail: bool = False) -> t.List[RepoEvent]:
        with self.tracker.track(event) as changes:
            if fail:
                raise HandlerError

        return list(changes)

    def synchronize(self, did: str = DID, fail: bool = False, download: bool = True) -> t.List[RepoEvent]:
        with self.tracker.synchronize(did, download=download) as changes:
            if fail:
                raise HandlerError

        return list(changes)

    def add(self, did: str) -> None:
        self.tracker.add(did)

    def get_due(self, waiting_for: t.Any = None) -> t.List[str]:
        return self.tracker.get_due(waiting_for=waiting_for)

    def count_waiting(self) -> t.Dict[t.Any, int]:
        return self.tracker.count_waiting()

    def close(self) -> None:
        self.tracker.close()


class AsyncDriver:
    def __init__(self, world: World, state: t.Any, **options: t.Any) -> None:
        async def handle(request: httpx.Request) -> httpx.Response:
            for event in world.next_arrivals():
                await self._track(event, False)

            return world.answer(request)

        self._loop = asyncio.new_event_loop()
        resolver = AsyncIdResolver()
        resolver._did = _AsyncDidResolver(world, self._track)
        self.tracker = AsyncRepoTracker(state, resolver, transport=httpx.MockTransport(handle), **options)

    @property
    def stats(self) -> TrackerStats:
        return self.tracker.stats

    async def _track(self, event: t.Any, fail: bool = False) -> t.List[RepoEvent]:
        async with self.tracker.track(event) as changes:
            if fail:
                raise HandlerError

        return list(changes)

    async def _synchronize(self, did: str, fail: bool, download: bool = True) -> t.List[RepoEvent]:
        async with self.tracker.synchronize(did, download=download) as changes:
            if fail:
                raise HandlerError

        return list(changes)

    def track(self, event: t.Any, fail: bool = False) -> t.List[RepoEvent]:
        return self._loop.run_until_complete(self._track(event, fail))

    def synchronize(self, did: str = DID, fail: bool = False, download: bool = True) -> t.List[RepoEvent]:
        return self._loop.run_until_complete(self._synchronize(did, fail, download))

    def add(self, did: str) -> None:
        self._loop.run_until_complete(self.tracker.add(did))

    def get_due(self, waiting_for: t.Any = None) -> t.List[str]:
        return self._loop.run_until_complete(self.tracker.get_due(waiting_for=waiting_for))

    def count_waiting(self) -> t.Dict[t.Any, int]:
        return self._loop.run_until_complete(self.tracker.count_waiting())

    def close(self) -> None:
        self._loop.run_until_complete(self.tracker.close())
        self._loop.run_until_complete(self._loop.shutdown_default_executor())
        self._loop.close()


Driver = t.Union[SyncDriver, AsyncDriver]


class Scenario:
    """One tracker with its world and its state."""

    def __init__(self, driver_type: t.Type[t.Any], state: t.Optional[t.Any] = None) -> None:
        self.world = World()
        self.state: t.Any = MemorySyncState() if state is None else state
        self._driver_type = driver_type
        self._drivers: t.List[Driver] = []

    def start(self, **options: t.Any) -> Driver:
        driver: Driver = self._driver_type(self.world, self.state, **options)
        self._drivers.append(driver)
        return driver

    def get_state(self, did: str = DID) -> RepoState:
        state = self.state.get(did)
        assert state is not None
        return t.cast('RepoState', state)

    def close(self) -> None:
        for driver in self._drivers:
            driver.close()
