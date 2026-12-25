import threading
import typing as t
from collections import Counter
from dataclasses import dataclass

import typing_extensions as te

Records = t.Mapping[str, t.Optional[str]]

#: Why a repository is not synchronized. `backfill`: it is new and was not fetched yet. `gap`: events are missing.
#: `key`: its DID document, which has the signing key and the host, could not be looked up. `host`: the host failed.
#: `too_large`: it is over the size limit. `invalid`: what the host sent failed verification. `status`: the account was
#: inactive but goes on, so the host is asked whether it returned.
Reason = t.Literal['backfill', 'gap', 'key', 'host', 'too_large', 'invalid', 'status']


@dataclass(frozen=True)
class RepoState:
    """What is known about a followed repository."""

    did: str
    rev: t.Optional[str] = None  #: Revision of the last commit that was applied.
    data: t.Optional[str] = None  #: CID of the root of the tree in that commit.
    synchronized: bool = True  #: False if events were missed and the whole repository has to be fetched.
    inactive: t.Optional[str] = None  #: Why the account is inactive. None if it is active.
    attempts: int = 0  #: Failed attempts to synchronize in a row.
    retry_at: float = 0.0  #: Unix time before which not to try again.
    error: t.Optional[str] = None  #: Why the last attempt failed.
    reason: t.Optional[Reason] = None  #: What the repository waits for. None if it is synchronized.


class SyncStateStore(te.Protocol):
    """Storage of the state of repositories. Must be thread-safe.

    Records are kept as CIDs by path, `collection/rkey`: they tell what changed when a repository is fetched again.
    """

    def get(self, did: str) -> t.Optional[RepoState]:
        """Get the state of a repository, or None if it is unknown."""
        ...

    def save(self, state: RepoState, records: Records) -> None:
        """Save the state and changed records together, or nothing at all. A record without a CID is removed."""
        ...

    def get_records(self, did: str) -> t.Dict[str, str]:
        """Get the CIDs of the records of a repository by path."""
        ...

    def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get DIDs of active accounts to synchronize whose `retry_at` has come, the earliest first."""
        ...

    def count_waiting(self) -> t.Dict[Reason, int]:
        """Count active accounts to synchronize by reason, those whose `retry_at` has not come included."""
        ...

    def get_cursor(self, source: str) -> t.Optional[int]:
        """Get the position in a stream, or None if none is stored."""
        ...

    def set_cursor(self, source: str, cursor: int) -> None:
        """Store the position in a stream."""
        ...


class AsyncSyncStateStore(te.Protocol):
    """Asynchronous counterpart of :class:`SyncStateStore`."""

    async def get(self, did: str) -> t.Optional[RepoState]:
        """Get the state of a repository, or None if it is unknown."""
        ...

    async def save(self, state: RepoState, records: Records) -> None:
        """Save the state and changed records together, or nothing at all. A record without a CID is removed."""
        ...

    async def get_records(self, did: str) -> t.Dict[str, str]:
        """Get the CIDs of the records of a repository by path."""
        ...

    async def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get DIDs of active accounts to synchronize whose `retry_at` has come, the earliest first."""
        ...

    async def count_waiting(self) -> t.Dict[Reason, int]:
        """Count active accounts to synchronize by reason, those whose `retry_at` has not come included."""
        ...

    async def get_cursor(self, source: str) -> t.Optional[int]:
        """Get the position in a stream, or None if none is stored."""
        ...

    async def set_cursor(self, source: str, cursor: int) -> None:
        """Store the position in a stream."""
        ...


def is_due(state: RepoState) -> bool:
    """Tell whether the repository waits to be synchronized."""
    return not state.synchronized and state.inactive is None


class MemorySyncState:
    """State in memory, for both trackers.

    Warning:
        It is lost on restart: every repository then starts as an unknown one.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._states: t.Dict[str, RepoState] = {}
        self._records: t.Dict[str, t.Dict[str, str]] = {}
        self._waiting: t.Dict[str, float] = {}
        self._cursors: t.Dict[str, int] = {}

    def get(self, did: str) -> t.Optional[RepoState]:
        """Get the state of a repository, or None if it is unknown."""
        with self._lock:
            return self._states.get(did)

    def save(self, state: RepoState, records: Records) -> None:
        """Save the state and changed records together, or nothing at all. A record without a CID is removed."""
        with self._lock:
            self._states[state.did] = state
            if is_due(state):
                self._waiting[state.did] = state.retry_at
            else:
                self._waiting.pop(state.did, None)

            stored = self._records.setdefault(state.did, {})
            for path, cid in records.items():
                if cid is None:
                    stored.pop(path, None)
                else:
                    stored[path] = cid

    def get_records(self, did: str) -> t.Dict[str, str]:
        """Get the CIDs of the records of a repository by path."""
        with self._lock:
            return dict(self._records.get(did, {}))

    def get_due(self, now: float, limit: int) -> t.List[str]:
        """Get DIDs of active accounts to synchronize whose `retry_at` has come, the earliest first."""
        with self._lock:
            due = sorted((retry_at, did) for did, retry_at in self._waiting.items() if retry_at <= now)

        return [did for _, did in due[:limit]]

    def count_waiting(self) -> t.Dict[Reason, int]:
        """Count active accounts to synchronize by reason, those whose `retry_at` has not come included."""
        with self._lock:
            reasons = [self._states[did].reason for did in self._waiting]

        return dict(Counter(reason for reason in reasons if reason is not None))

    def get_cursor(self, source: str) -> t.Optional[int]:
        """Get the position in a stream, or None if none is stored."""
        with self._lock:
            return self._cursors.get(source)

    def set_cursor(self, source: str, cursor: int) -> None:
        """Store the position in a stream."""
        with self._lock:
            self._cursors[source] = cursor
