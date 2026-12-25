from dataclasses import dataclass


@dataclass(frozen=True)
class IndexerStats:
    """Number of events since the indexer was created."""

    handled: int = 0  #: Events for which handlers were called.
    invalid: int = 0  #: Records that did not match their lexicon.
    retried: int = 0  #: Repeated attempts of handlers.
    skipped: int = 0  #: Handlers that failed on every attempt and were passed over.
