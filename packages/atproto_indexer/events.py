import typing as t
from dataclasses import dataclass

from atproto_core.cid import CID
from atproto_repo.sync.events import AccountEvent, IdentityEvent

__all__ = ['AccountEvent', 'DeleteEvent', 'IdentityEvent', 'InvalidRecord', 'RecordEvent']

R_co = t.TypeVar('R_co', covariant=True)


@dataclass(frozen=True)
class _Change:
    """What the events of records have in common."""

    did: str
    rev: str  #: Revision of the repository that has the change.
    collection: str
    rkey: str

    @property
    def uri(self) -> str:
        """Get AT URI of the record."""
        return f'at://{self.did}/{self.collection}/{self.rkey}'


@dataclass(frozen=True)
class RecordEvent(_Change, t.Generic[R_co]):
    """A record was created or updated."""

    action: t.Literal['create', 'update']
    record: R_co  #: Validated record.
    cid: t.Optional[CID] = None  #: None if the source does not tell it.
    live: bool = True  #: False if it comes from a backfill or from the recovery of a gap.


@dataclass(frozen=True)
class DeleteEvent(_Change):
    """A record was deleted. It may be one that was never seen or was not valid."""

    live: bool = True  #: False if it comes from the recovery of a gap.


@dataclass(frozen=True)
class InvalidRecord(_Change):
    """A created or updated record that does not match its lexicon. An earlier version of it is gone."""

    action: t.Literal['create', 'update']
    record: t.Optional[t.Dict[str, t.Any]]  #: Record as it came. None if the source could not decode it.
    error: Exception  #: What is wrong with it.
    cid: t.Optional[CID] = None  #: None if the source does not tell it.
    live: bool = True  #: False if it comes from a backfill or from the recovery of a gap.
