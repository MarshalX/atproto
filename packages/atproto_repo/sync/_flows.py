import asyncio
import logging
import threading
import time
import typing as t
from collections import Counter
from dataclasses import replace

from atproto_core._effects import YIELD, Flow, call, call_blocking
from atproto_core._locks import KeyedLocks
from atproto_core._safe_http import AsyncHttpClient, HttpClient, HttpRequestError, ResponseTooLargeError
from atproto_core.exceptions import AtProtocolError
from atproto_identity.exceptions import DidNotFoundError
from atproto_identity.resolver import AsyncIdResolver, IdResolver

from atproto_repo.exceptions import CommitSignatureError
from atproto_repo.sync._changes import Changes, RepoEvents, advance, compare
from atproto_repo.sync._fetch import Fetcher, FetchError, Snapshot
from atproto_repo.sync._hosts import Hosts, backoff
from atproto_repo.sync._identity import Identities
from atproto_repo.sync._messages import Account, Commit, Identity, Sync, get_did
from atproto_repo.sync._queues import Queue, Unverified
from atproto_repo.sync.events import AccountEvent, IdentityEvent
from atproto_repo.sync.state import AsyncSyncStateStore, Reason, RepoState, SyncStateStore
from atproto_repo.sync.stats import TrackerStats
from atproto_repo.verify import Policy, Verified, verify_commit, verify_sync

if t.TYPE_CHECKING:
    from atproto_core.did_doc import DidDocument

_logger = logging.getLogger(__name__)

OnUnknown = t.Literal['follow', 'backfill']
WaitingFor = t.Literal['key', 'download']

_Lock = t.Union[threading.Lock, asyncio.Lock]

_FIRST_RETRY_DELAY: t.Final = 60.0
_MAX_KEY_RETRY_DELAY: t.Final = 300.0
_MAX_FETCHES: t.Final = 3
_MAX_ERROR_LENGTH: t.Final = 300
_MAX_UNVERIFIED_SIZE: t.Final = 64 * 1024 * 1024

# these tell about the server that sent the event and not about the account
_SERVER_STATUSES: t.Final = frozenset({'desynchronized', 'throttled'})


class _NoKeyError(AtProtocolError):
    """The signing key could not be looked up, so nothing is known about the event."""


def _get_missing(state: RepoState) -> Reason:
    return 'backfill' if state.rev is None else 'gap'


def _get_reason(error: AtProtocolError) -> Reason:
    if isinstance(error, _NoKeyError):
        return 'key'
    if isinstance(error, FetchError):
        return error.reason
    if isinstance(error, ResponseTooLargeError):
        return 'too_large'

    return 'host' if isinstance(error, HttpRequestError) else 'invalid'


def _postpone(state: RepoState, reason: Reason, error: str) -> RepoState:
    attempts = state.attempts + 1
    delay = backoff(attempts, _FIRST_RETRY_DELAY)
    return replace(
        state,
        synchronized=False,
        attempts=attempts,
        retry_at=time.time() + (min(delay, _MAX_KEY_RETRY_DELAY) if reason == 'key' else delay),
        error=error[:_MAX_ERROR_LENGTH],
        reason='status' if state.reason == 'status' else reason,
    )


class TrackerFlows:
    def __init__(
        self,
        store: t.Union[SyncStateStore, AsyncSyncStateStore],
        resolver: t.Union[IdResolver, AsyncIdResolver],
        http: t.Union[HttpClient, AsyncHttpClient],
        lock_factory: t.Callable[[], _Lock],
        policy: Policy,
        on_unknown: OnUnknown,
        max_queue_size: int,
        max_per_host: int,
    ) -> None:
        self._store = store
        self._identities = Identities(resolver.did)
        self._fetcher = Fetcher(http, self._identities, Hosts(max_per_host))
        self._policy: Policy = policy
        self._on_unknown = on_unknown
        self._max_queue_size = max_queue_size

        self._locks: KeyedLocks[_Lock] = KeyedLocks(lock_factory)
        self._held: t.Dict[str, _Lock] = {}
        self._queues: t.Dict[str, Queue] = {}
        self._unverified = Unverified(max_queue_size, _MAX_UNVERIFIED_SIZE)
        self._counts: t.Counter[str] = Counter()
        self._counts_lock = threading.Lock()

    @property
    def stats(self) -> TrackerStats:
        with self._counts_lock:
            return TrackerStats(**self._counts)

    def lock_flow(self, did: str) -> Flow[None]:
        lock = self._locks.enter(did)
        try:
            yield call(lock.acquire)
        except BaseException:
            self._locks.leave(did)
            raise

        self._held[did] = lock

    def unlock(self, did: str) -> None:
        self._held.pop(did).release()
        self._locks.leave(did)

    def save_flow(self, changes: Changes) -> Flow[None]:
        if changes.state is not None:
            yield call(self._store.save, changes.state, changes.records)
            if changes.state.synchronized or changes.state.inactive is not None:
                self._unverified.forget(changes.state.did)
            else:
                self._unverified.postpone(changes.state.did, changes.state.retry_at)

        with self._counts_lock:
            self._counts.update(changes.counts)

    def get_due_flow(self, limit: int, waiting_for: t.Optional[WaitingFor]) -> Flow[t.List[str]]:
        busy = set(self._queues)
        if waiting_for == 'key':
            waiting = self._unverified.get_due(time.time(), limit + len(busy))
            return [did for did in waiting if did not in busy][:limit]
        if waiting_for == 'download':
            busy.update(self._unverified.dids)

        dids: t.List[str] = yield call(self._store.get_due, time.time(), limit + len(busy))
        return [did for did in dids if did not in busy][:limit]

    def track_flow(self, event: t.Union[Commit, Sync, Identity, Account]) -> Flow[Changes]:
        """Get the changes of an event. The caller holds the lock of the repository."""
        if isinstance(event, Identity):
            yield from self._identities.forget_flow(event.did)
            return Changes(events=RepoEvents([IdentityEvent(event.did, event.handle)]))

        if isinstance(event, Account):
            return (yield from self._track_account_flow(event))

        did = get_did(event)
        state: t.Optional[RepoState] = yield call(self._store.get, did)
        changes = None if state is None else self._pass_over(state, event)
        if changes is not None:
            return changes

        try:
            verified = yield from self._verify_flow(did, event)
        except _NoKeyError as e:
            return self._pass_without_key(state, event, e)
        except AtProtocolError as e:
            _logger.warning('Rejected an event of %s at rev %s: %s', did, event.rev, e)
            return self._reject(state, did, e)

        queue = self._queues.get(did)
        if queue is not None:
            queue.add(event, verified)
            return Changes(counts=Counter(queued=1))

        if state is not None and state.inactive is not None:
            return self._doubt_status(state)

        is_first = isinstance(event, Commit) and event.since is None and event.prev_data is None
        is_whole = is_first and verified.inductive
        if state is None and self._on_unknown == 'backfill' and not is_whole:
            return Changes(RepoState(did, synchronized=False, reason='backfill'))

        return advance(state, did, event, verified) or self._note_gap(state, event)

    def _pass_over(self, state: RepoState, event: t.Union[Commit, Sync]) -> t.Optional[Changes]:
        """Get what to do with an event that is not to be verified now, or None if it is."""
        if state.rev is not None and event.rev <= state.rev:
            return Changes(counts=Counter(replayed=1))
        if state.inactive is not None or state.did in self._queues:
            return None
        if state.did in self._unverified:
            return self._wait_for_key(state, event)

        return None if state.synchronized else Changes(counts=Counter(skipped=1))

    @staticmethod
    def _doubt_status(state: RepoState) -> Changes:
        """Ask the host about an inactive account that has a new commit: the event of its return may be missed."""
        return Changes(
            replace(state, inactive=None, synchronized=False, attempts=0, retry_at=0.0, error=None, reason='status'),
            counts=Counter(desynchronized=1),
        )

    def _pass_without_key(
        self, state: t.Optional[RepoState], event: t.Union[Commit, Sync], error: _NoKeyError
    ) -> Changes:
        did = get_did(event)
        queue = self._queues.get(did)
        if queue is None:
            if state is None:
                return self._wait_to_follow(event, error)
            if state.inactive is not None:
                return Changes(counts=Counter(skipped=1))

            return self._wait_for_key(_postpone(state, 'key', str(error)), event)

        if did not in self._unverified:
            queue.overflow()  # what is fetched now may lack this event
            return Changes(counts=Counter(rejected=1))

        self._unverified.add(did, event)
        return Changes(counts=Counter(queued=1))

    def _note_gap(self, state: t.Optional[RepoState], event: t.Union[Commit, Sync]) -> Changes:
        did = get_did(event)
        since = event.since if isinstance(event, Commit) else None
        known = None if state is None else state.rev
        _logger.info('%s has a gap: rev %s comes after %s, but %s is known', did, event.rev, since, known)

        return self._desynchronize(state, did)

    def _wait_for_key(self, state: RepoState, event: t.Union[Commit, Sync]) -> Changes:
        is_kept = self._unverified.add(state.did, event)
        reason: Reason = 'key' if is_kept else _get_missing(state)
        return Changes(replace(state, synchronized=False, reason=reason), counts=Counter(queued=1))

    def _wait_to_follow(self, event: t.Union[Commit, Sync], error: _NoKeyError) -> Changes:
        """Let the first event of a repository wait for the key, if there may be one."""
        did = get_did(event)
        is_unknown = isinstance(error.__cause__, DidNotFoundError)
        if self._on_unknown == 'follow' and not is_unknown and self._unverified.add(did, event):
            return Changes(_postpone(RepoState(did), 'key', str(error)), counts=Counter(queued=1))

        _logger.warning('Passed over an event of %s at rev %s: %s', did, event.rev, error)
        return self._reject(None, did, error)

    def _track_account_flow(self, event: Account) -> Flow[Changes]:
        if event.status in _SERVER_STATUSES:
            return Changes(counts=Counter(skipped=1))

        changes = Changes(events=RepoEvents([AccountEvent(event.did, event.active, event.status)]))
        state: t.Optional[RepoState] = yield call(self._store.get, event.did)
        if state is None:
            return changes
        if state.reason == 'status':
            state = replace(state, attempts=0, retry_at=0.0, error=None, reason=_get_missing(state))

        if event.active:
            changes.state = replace(state, inactive=None)
        elif event.status == 'deleted':
            yield from self._delete_flow(event.did, changes)
        else:
            changes.state = replace(state, inactive=event.status or 'inactive')

        return changes

    def _delete_flow(self, did: str, changes: Changes) -> Flow[None]:
        known: t.Dict[str, str] = yield call(self._store.get_records, did)
        changes.state = RepoState(did, synchronized=False, inactive='deleted', reason='gap')
        changes.records = dict.fromkeys(known)

    def _verify_flow(self, did: str, event: t.Union[Commit, Sync]) -> Flow[Verified]:
        signing_key = yield from self._get_key_flow(did, self._identities.get_flow(did))
        try:
            return self._verify(event, signing_key)
        except CommitSignatureError:
            new_signing_key = yield from self._get_key_flow(did, self._identities.refresh_flow(did))
            if new_signing_key == signing_key:
                raise

        return self._verify(event, new_signing_key)

    @staticmethod
    def _get_key_flow(did: str, lookup: Flow['DidDocument']) -> Flow[t.Optional[str]]:
        try:
            document = yield from lookup
        except AtProtocolError as e:
            raise _NoKeyError(f'Could not look up the signing key of {did}: {e}') from e

        return document.get_did_key()

    def _verify(self, event: t.Union[Commit, Sync], signing_key: t.Optional[str]) -> Verified:
        if signing_key is None:
            raise CommitSignatureError('DID document has no signing key')
        if isinstance(event, Sync):
            return verify_sync(event, signing_key)

        return verify_commit(event, signing_key, policy=self._policy)

    def _reject(self, state: t.Optional[RepoState], did: str, error: AtProtocolError) -> Changes:
        changes = Changes(counts=Counter(rejected=1))
        # an event that the account did not sign says nothing about its repository
        if isinstance(error, CommitSignatureError) or did in self._queues:
            return changes
        if (state is None and self._on_unknown == 'follow') or (state is not None and state.inactive is not None):
            return changes

        changes.extend(self._desynchronize(state, did))
        return changes

    @staticmethod
    def _desynchronize(state: t.Optional[RepoState], did: str) -> Changes:
        state = state or RepoState(did)
        return Changes(
            replace(state, synchronized=False, attempts=0, retry_at=0.0, error=None, reason=_get_missing(state)),
            counts=Counter(desynchronized=1),
        )

    def start_fetch_flow(self, did: str, download: bool) -> Flow[bool]:
        """Prepare to fetch a repository. The caller holds the lock.

        Returns:
            Whether to fetch it: another fetch may be running, the account may be inactive, or no events may wait for
            the signing key if nothing is to be downloaded.
        """
        if not download and did not in self._unverified:
            return False

        state: RepoState = (yield call(self._store.get, did)) or RepoState(did)
        if did in self._queues or state.inactive is not None:
            return False

        if state.synchronized:
            yield call(self._store.save, replace(state, synchronized=False, reason=_get_missing(state)), {})

        self._queues[did] = Queue(self._max_queue_size)
        return True

    def add_flow(self, did: str) -> Flow[None]:
        """Make a repository due if it is unknown. The caller holds the lock."""
        if (yield call(self._store.get, did)) is None:
            yield call(self._store.save, RepoState(did, synchronized=False, reason='backfill'), {})

    def end_fetch(self, did: str) -> None:
        self._queues.pop(did, None)

    def count_waiting_flow(self) -> Flow[t.Dict[Reason, int]]:
        counts: t.Dict[Reason, int] = yield call(self._store.count_waiting)
        return counts

    def fetch_flow(self, did: str, download: bool) -> Flow[t.Union[Snapshot, Changes, AtProtocolError, None]]:
        """Fetch a repository and take its lock, which the caller must release. Nobody waits for the download.

        Returns:
            The repository, the changes of the events that only waited for the signing key, or why there is neither.
            None if the repository would have to be downloaded.
        """
        try:
            return (yield from self._fetch_flow(did, download))
        except BaseException:
            self.end_fetch(did)
            raise

    def _fetch_flow(self, did: str, download: bool) -> Flow[t.Union[Snapshot, Changes, AtProtocolError, None]]:
        if did in self._unverified:
            changes = yield from self._catch_up_flow(did)
            if changes is not None:
                return changes
        if not download:
            yield from self.lock_flow(did)
            return None

        for _ in range(_MAX_FETCHES):
            result: t.Union[Snapshot, AtProtocolError]
            try:
                result = yield from self._fetcher.fetch_flow(did)
            except AtProtocolError as e:
                result = e

            yield from self.lock_flow(did)
            if isinstance(result, AtProtocolError) or not self._queues[did].overflowed:
                return result

            self._queues[did] = Queue(self._max_queue_size)
            self.unlock(did)

        yield from self.lock_flow(did)
        return FetchError('Too many events arrived while the repository was fetched', reason='gap')

    def _catch_up_flow(self, did: str) -> Flow[t.Optional[Changes]]:
        """Verify the events that waited for the signing key.

        Returns:
            Their changes, with the lock taken. None, without the lock, if the repository has to be fetched.
        """
        try:
            yield from self._get_key_flow(did, self._identities.get_flow(did))
        except AtProtocolError:
            _logger.debug('Signing key of %s is still not available', did)

        yield from self.lock_flow(did)
        try:
            changes = yield from self._verify_waiting_flow(did)
        except BaseException:
            self.unlock(did)
            raise

        if changes is None:
            self._unverified.forget(did)
            self.unlock(did)

        return changes

    def _verify_waiting_flow(self, did: str) -> Flow[t.Optional[Changes]]:
        previous: RepoState = (yield call(self._store.get, did)) or RepoState(did)
        if previous.inactive is not None:
            return Changes(counts=Counter(skipped=1))
        if did not in self._unverified:
            return None

        changes = Changes(replace(previous, synchronized=True, attempts=0, retry_at=0.0, error=None, reason=None))
        for event in self._unverified.get(did):
            state = changes.state
            if state is None or (state.rev is not None and event.rev <= state.rev):
                continue

            yield YIELD
            try:
                verified = yield from self._verify_flow(did, event)
            except _NoKeyError as e:
                return self._fail(previous, e)
            except AtProtocolError as e:
                if previous.rev is not None and not isinstance(e, CommitSignatureError):
                    return None

                changes.counts['rejected'] += 1
                continue

            later = advance(state, did, event, verified)
            if later is None:
                return None

            changes.extend(later)

        queue = self._queues[did]
        self._drain(queue, previous, changes)
        is_whole = changes.state is not None and changes.state.synchronized and not queue.overflowed

        return changes if is_whole else None

    def synchronize_flow(self, did: str, result: t.Union[Snapshot, Changes, AtProtocolError, None]) -> Flow[Changes]:
        """Get the changes that a fetched repository brings. The caller holds the lock."""
        if isinstance(result, Changes):
            return result

        state: RepoState = (yield call(self._store.get, did)) or RepoState(did)
        if state.inactive is not None:
            return Changes(counts=Counter(skipped=1))
        if result is None:
            return self._desynchronize(state, did)

        if isinstance(result, Snapshot) and state.rev is not None and result.commit.rev < state.rev:
            result = FetchError(f'Host has rev {result.commit.rev}, older than {state.rev}')
        if isinstance(result, AtProtocolError):
            failure = self._fail(state, result)
            if failure.state is not None and failure.state.inactive == 'deleted':
                yield from self._delete_flow(did, failure)

            return failure

        known: t.Dict[str, str] = yield call(self._store.get_records, did)
        changes: Changes = yield call_blocking(compare, did, known, result)
        if state.reason == 'status':
            returned = RepoEvents([AccountEvent(did, active=True)])
            returned.extend(changes.events)
            changes.events = returned

        self._drain(self._queues[did], state, changes)

        return changes

    @staticmethod
    def _fail(state: RepoState, error: AtProtocolError) -> Changes:
        wait = error.wait if isinstance(error, FetchError) else None
        if wait is not None:
            return Changes(replace(state, retry_at=time.time() + wait))

        _logger.info('Could not synchronize %s: %s', state.did, error)
        changes = Changes(_postpone(state, _get_reason(error), str(error)), counts=Counter(failed=1))

        inactive = error.inactive if isinstance(error, FetchError) else None
        if state.reason == 'status' and isinstance(error, FetchError) and error.is_unknown:
            inactive = 'deleted'
        if inactive is not None:
            changes.state = replace(state, inactive=inactive, reason=_get_missing(state))
            changes.events.append(AccountEvent(state.did, active=False, status=inactive))

        return changes

    @staticmethod
    def _drain(queue: Queue, previous: RepoState, changes: Changes) -> None:
        """Apply the events that arrived during the fetch and are newer than what was fetched."""
        for event, verified in queue.items:
            state = changes.state
            if state is None or (state.rev is not None and event.rev <= state.rev):
                continue

            later = advance(state, state.did, event, verified)
            if later is None:
                gap = replace(state, attempts=previous.attempts)
                changes.state = _postpone(gap, 'gap', 'Events that arrived during the fetch do not continue it')
                changes.counts['desynchronized'] += 1
                return

            changes.extend(later)
