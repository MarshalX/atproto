from dataclasses import dataclass


@dataclass(frozen=True)
class TrackerStats:
    """Number of events and fetches since the tracker was created."""

    applied: int = 0  #: Commits that continued the known state, and `#sync` events that confirmed it.
    #: Applied commits that could not be checked against the previous state. Only `lenient` lets them through.
    unverified: int = 0
    replayed: int = 0  #: Events not newer than the known state.
    rejected: int = 0  #: Events that failed verification.
    desynchronized: int = 0  #: Times a repository was found to have a gap.
    queued: int = 0  #: Events that waited for the repository to be fetched or for its signing key.
    skipped: int = 0  #: Events of inactive accounts and of repositories that were to be fetched later.
    synchronized: int = 0  #: Repositories fetched and compared.
    failed: int = 0  #: Attempts to synchronize that failed.
    invalid_records: int = 0  #: Records that are not objects, for which no event is made.
