import typing as t
from dataclasses import dataclass

from atproto_core.cid import CID


@dataclass(frozen=True)
class RecordEvent:
    """A record was created, updated or deleted."""

    did: str
    rev: str  #: Revision of the repository that has the change.
    action: t.Literal['create', 'update', 'delete']
    collection: str
    rkey: str
    cid: t.Optional[CID] = None  #: None for a delete.
    record: t.Optional[t.Dict[str, t.Any]] = None  #: Decoded DAG-CBOR. None for a delete.
    live: bool = True  #: False if it was found by comparing the whole repository after a gap or for a backfill.
    #: False if the event could not be checked against the previous state, so others may have been left out.
    inductive: bool = True

    @property
    def uri(self) -> str:
        """Get AT URI of the record."""
        return f'at://{self.did}/{self.collection}/{self.rkey}'


@dataclass(frozen=True)
class IdentityEvent:
    """The DID document of an account may have changed."""

    did: str
    handle: t.Optional[str] = None  #: As the event claims. It is not verified.


@dataclass(frozen=True)
class AccountEvent:
    """An account became active or inactive."""

    did: str
    active: bool
    status: t.Optional[str] = None  #: Why it is inactive: `deleted`, `takendown`, `suspended`, `deactivated`...


RepoEvent = t.Union[RecordEvent, IdentityEvent, AccountEvent]
