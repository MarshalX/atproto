import typing as t
from collections import Counter
from dataclasses import dataclass, field

import typing_extensions as te

from atproto_repo.sync._fetch import Snapshot
from atproto_repo.sync._messages import Commit, Sync
from atproto_repo.sync.events import RecordEvent, RepoEvent
from atproto_repo.sync.state import RepoState
from atproto_repo.verify import Verified

if t.TYPE_CHECKING:
    from atproto_core.cid import CID

_Action = t.Literal['create', 'update', 'delete']


class _RecordChange(t.NamedTuple):
    commit: Verified
    action: _Action
    path: str
    cid: t.Optional['CID']
    live: bool

    def to_event(self) -> RecordEvent:
        collection, rkey = self.path.split('/')
        return RecordEvent(
            did=self.commit.commit.did,
            rev=self.commit.commit.rev,
            action=self.action,
            collection=collection,
            rkey=rkey,
            cid=self.cid,
            record=None if self.cid is None else self.commit.blocks[self.cid],
            live=self.live,
            inductive=self.commit.inductive or not self.live,
        )


class RepoEvents(t.Sequence[RepoEvent]):
    """Events in their order. A record is decoded when its event is read, so a repository does not fill the memory."""

    def __init__(self, items: t.Iterable[t.Union[RepoEvent, _RecordChange]] = ()) -> None:
        self._items = list(items)

    @t.overload
    def __getitem__(self, index: int) -> RepoEvent: ...

    @t.overload
    def __getitem__(self, index: slice) -> 'RepoEvents': ...

    @te.override
    def __getitem__(self, index: t.Union[int, slice]) -> t.Union[RepoEvent, 'RepoEvents']:
        if isinstance(index, slice):
            return RepoEvents(self._items[index])

        item = self._items[index]
        return item.to_event() if isinstance(item, _RecordChange) else item

    @te.override
    def __len__(self) -> int:
        return len(self._items)

    def append(self, item: t.Union[RepoEvent, _RecordChange]) -> None:
        self._items.append(item)

    def extend(self, later: 'RepoEvents') -> None:
        self._items += later._items


@dataclass
class Changes:
    """Changes that take effect when their events are handled."""

    state: t.Optional[RepoState] = None
    events: RepoEvents = field(default_factory=RepoEvents)
    records: t.Dict[str, t.Optional[str]] = field(default_factory=dict)
    counts: t.Counter[str] = field(default_factory=Counter)

    def add_record(self, change: _RecordChange) -> None:
        self.records[change.path] = None if change.cid is None else str(change.cid)
        self.events.append(change)

    def extend(self, later: 'Changes') -> None:
        self.state = later.state
        self.events.extend(later.events)
        self.records.update(later.records)
        self.counts += later.counts


def advance(
    state: t.Optional[RepoState], did: str, event: t.Union[Commit, Sync], verified: Verified
) -> t.Optional[Changes]:
    """Apply an event that continues the state.

    Returns:
        The changes, or None if events between the state and this one are missing.
    """
    if state is not None and state.rev is None:
        # no event of the repository was applied yet
        state = None

    data = str(verified.commit.data)
    changes = Changes(RepoState(did, event.rev, data), counts=Counter(applied=1))

    if isinstance(event, Sync):
        return changes if state is None or state.data == data else None

    if state is not None:
        # the policy decided already whether an event may come without `prevData`
        is_same_tree = event.prev_data is None or str(event.prev_data) == state.data
        if event.since != state.rev or not is_same_tree:
            return None

    changes.counts['unverified'] = int(not verified.inductive)
    for op in event.ops:
        changes.add_record(_RecordChange(verified, t.cast('_Action', op.action), op.path, op.cid, True))

    return changes


def compare(did: str, known: t.Mapping[str, str], snapshot: Snapshot) -> Changes:
    changes = Changes(RepoState(did, snapshot.commit.rev, str(snapshot.commit.data)), counts=Counter(synchronized=1))
    commit = Verified(snapshot.commit, inductive=False, blocks=snapshot.blocks)

    for path in sorted(known.keys() | snapshot.records.keys()):
        cid = snapshot.records.get(path)
        if cid is None:
            changes.add_record(_RecordChange(commit, 'delete', path, None, False))
        elif known.get(path) == str(cid):
            continue
        elif cid in snapshot.invalid:
            changes.records[path] = str(cid)
            changes.counts['invalid_records'] += 1
        else:
            changes.add_record(_RecordChange(commit, 'update' if path in known else 'create', path, cid, False))

    return changes
