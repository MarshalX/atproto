"""Repository of one account of the in-memory PDS."""

import typing as t

import libipld
from atproto_core.cid import CID
from atproto_repo import CommitDiff, CreateRecord, DeleteRecord, RepoCommit, RepoWriter, UpdateRecord, Write
from atproto_repo._blocks import block_cid
from atproto_repo._tid import next_tid
from atproto_repo.exceptions import InvalidWriteError
from atproto_server.exceptions import InvalidRequestError

from atproto_testing._blobs import Blob
from atproto_testing._records import BlobReference, find_blobs, get_unique_subject

if t.TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey


class StoredRecord(t.NamedTuple):
    """Record with its key."""

    rkey: str
    cid: CID
    value: t.Dict[str, t.Any]


#: Collection and unique subject of a record.
_SubjectKey = t.Tuple[str, str]


def _get_path(write: Write) -> str:
    return f'{write.collection}/{write.rkey}'


class Repository:
    """Commits, records and blobs of an account.

    Args:
        did: DID of the account.
        signing_key: Private key of the account.
    """

    def __init__(self, did: str, signing_key: 'EllipticCurvePrivateKey') -> None:
        self.did = did
        self._blocks: t.Dict[CID, t.Any] = {}
        self._block_revs: t.Dict[CID, str] = {}
        self._writer = RepoWriter(did, signing_key, self._blocks)
        self._records: t.Dict[str, CID] = {}
        self._subjects: t.Dict[str, _SubjectKey] = {}
        self._subject_paths: t.Dict[_SubjectKey, t.Dict[str, None]] = {}
        self._blobs: t.Dict[str, Blob] = {}
        self._blob_cids: t.Dict[str, t.FrozenSet[str]] = {}
        self._last_rkey: t.Optional[str] = None
        self.first_diff = self._apply([])

    @staticmethod
    def compute_cid(write: t.Union[CreateRecord, UpdateRecord]) -> t.Optional[CID]:
        """Get the CID that a record would have, or :obj:`None` if it cannot be stored."""
        try:
            return block_cid(write.record)
        except (TypeError, ValueError):
            return None

    @property
    def head(self) -> CID:
        """CID of the current commit."""
        assert self._writer.head is not None
        return self._writer.head

    @property
    def commit(self) -> RepoCommit:
        """Current commit."""
        assert self._writer.commit is not None
        return self._writer.commit

    @property
    def collections(self) -> t.List[str]:
        """Collections that have records."""
        return sorted({path.partition('/')[0] for path in self._records})

    def create_rkey(self) -> str:
        """Get a record key that is greater than all given before."""
        self._last_rkey = next_tid(self._last_rkey)
        return self._last_rkey

    def get_cid(self, collection: str, rkey: str) -> t.Optional[CID]:
        """Get the CID of a record."""
        return self._records.get(f'{collection}/{rkey}')

    def count_records(self, collection: str) -> int:
        """Get the number of records in a collection."""
        return sum(path.startswith(f'{collection}/') for path in self._records)

    def get_record(self, collection: str, rkey: str) -> t.Optional[StoredRecord]:
        """Get a record."""
        cid = self.get_cid(collection, rkey)
        return None if cid is None else StoredRecord(rkey, cid, self._blocks[cid])

    def list_records(
        self, collection: str, limit: int, cursor: t.Optional[str], *, is_reversed: bool
    ) -> t.List[StoredRecord]:
        """Get records of a collection, the greatest keys first unless reversed."""
        prefix = f'{collection}/'
        rkeys = sorted((path[len(prefix) :] for path in self._records if path.startswith(prefix)), reverse=True)
        if is_reversed:
            rkeys.reverse()
        if cursor is not None:
            rkeys = [rkey for rkey in rkeys if (rkey > cursor if is_reversed else rkey < cursor)]

        return [
            StoredRecord(rkey, cid, self._blocks[cid])
            for rkey, cid in ((rkey, self._records[prefix + rkey]) for rkey in rkeys[:limit])
        ]

    def find_duplicates(self, collection: str, record: t.Dict[str, t.Any]) -> t.List[DeleteRecord]:
        """Get deletions of the records with the subject of a new like, repost, follow or block."""
        subject = get_unique_subject(record)
        if subject is None:
            return []

        paths = self._subject_paths.get((collection, subject), {})
        return [DeleteRecord(collection, path[len(collection) + 1 :]) for path in paths]

    def check_head(self, expected: CID) -> None:
        """Refuse a write that was made for another commit.

        Raises:
            :class:`InvalidRequestError`: The repository has another commit.
        """
        if expected != self.head:
            raise InvalidRequestError(f'Commit was at {self.head}', error='InvalidSwap')

    def write(self, writes: t.Sequence[Write]) -> CommitDiff:
        """Make a commit. Several writes to one record are done in their order, and the commit has their outcome.

        Raises:
            :class:`InvalidRequestError`: A write is malformed or refers to a missing blob.
            :class:`LookupError`: A new record exists already, or another one does not exist.
        """
        merged = self._merge(writes)

        blobs: t.Dict[str, t.Sequence[BlobReference]] = {}
        for write in writes:
            references = [] if isinstance(write, DeleteRecord) else find_blobs(dict(write.record))
            for reference in references:
                self._check_blob(reference)
            blobs[_get_path(write)] = references

        diff = self._apply(merged)
        self._link_blobs(merged, blobs)
        return diff

    def add_blob(self, blob: Blob) -> None:
        """Keep a blob until a record refers to it."""
        self._blobs.setdefault(str(blob.cid), blob)

    def get_blob(self, cid: str) -> t.Optional[Blob]:
        """Get a blob that a record refers to."""
        return self._blobs.get(cid) if self._is_linked(cid) else None

    def export(self, since: t.Optional[str]) -> bytes:
        """Get a CAR file of the repository, or of the blocks added after a revision."""
        if since is None:
            return self._writer.export()

        return self._encode({cid: block for cid, block in self._blocks.items() if self._block_revs[cid] > since})

    def export_commit(self) -> bytes:
        """Get a CAR file with nothing but the current commit."""
        return self._encode({self.head: self._blocks[self.head]})

    def export_blocks(self, cids: t.Sequence[CID]) -> bytes:
        """Get a CAR file of some blocks.

        Raises:
            :class:`InvalidRequestError`: A block does not exist.
        """
        missing = [str(cid) for cid in cids if cid not in self._blocks]
        if missing:
            raise InvalidRequestError(f'Could not find cids: {",".join(missing)}')

        return self._encode({cid: self._blocks[cid] for cid in cids})

    def prove_record(self, collection: str, rkey: str) -> bytes:
        """Get a CAR file that proves whether a record exists."""
        return self._writer.prove_record(collection, rkey)

    def _encode(self, blocks: t.Dict[CID, t.Any]) -> bytes:
        return libipld.encode_car([self.head], blocks)

    def _apply(self, writes: t.Sequence[Write]) -> CommitDiff:
        try:
            diff = self._writer.apply(writes)
        except InvalidWriteError as e:
            raise InvalidRequestError(str(e)) from e

        self._block_revs.update(dict.fromkeys(diff.new_blocks, diff.commit.rev))
        for write in writes:
            self._forget(_get_path(write))
        for op in diff.ops:
            if op.cid is not None:
                self._remember(op.path, op.cid)

        self._remove_blocks(diff)
        return diff

    def _remember(self, path: str, cid: CID) -> None:
        self._records[path] = cid
        subject = get_unique_subject(self._blocks[cid])
        if subject is not None:
            key = self._subjects[path] = (path.partition('/')[0], subject)
            self._subject_paths.setdefault(key, {})[path] = None

    def _forget(self, path: str) -> None:
        self._records.pop(path, None)
        key = self._subjects.pop(path, None)
        if key is None:
            return

        paths = self._subject_paths[key]
        del paths[path]
        if not paths:
            del self._subject_paths[key]

    def _remove_blocks(self, diff: CommitDiff) -> None:
        replaced = {op.prev for op in diff.ops if op.prev is not None}
        if replaced:
            replaced.difference_update(self._records.values())

        for cid in replaced:
            self._blocks.pop(cid, None)
        for cid in (*replaced, *diff.removed_cids):
            self._block_revs.pop(cid, None)

    def _merge(self, writes: t.Sequence[Write]) -> t.List[Write]:
        """Get one write per record that does the same as all of its writes."""
        last: t.Dict[str, Write] = {}
        for write in writes:
            path = _get_path(write)
            is_present = path in self._records if path not in last else not isinstance(last[path], DeleteRecord)
            if isinstance(write, CreateRecord) and is_present:
                raise LookupError(f'There is already a record at {path}')
            if not isinstance(write, CreateRecord) and not is_present:
                raise LookupError(f'There is no record at {path}')

            last[path] = write

        merged: t.List[Write] = []
        for path, write in last.items():
            if not isinstance(write, DeleteRecord):
                kind = UpdateRecord if path in self._records else CreateRecord
                merged.append(kind(write.collection, write.rkey, write.record))
            elif path in self._records:
                merged.append(write)

        return merged

    def _check_blob(self, reference: BlobReference) -> None:
        blob = self._blobs.get(reference.cid)
        if blob is None:
            raise InvalidRequestError(f'Could not find blob: {reference.cid}', error='BlobNotFound')
        if self._is_linked(reference.cid):
            return

        if reference.mime_type != blob.mime_type:
            raise InvalidRequestError(
                'Referenced Mimetype does not match stored blob. '
                f'Expected: {blob.mime_type}, Got: {reference.mime_type}',
                error='InvalidMimeType',
            )
        if reference.size != len(blob.data):
            raise InvalidRequestError(
                f'Referenced Size does not match stored blob. Expected: {len(blob.data)}, Got: {reference.size}',
                error='InvalidSize',
            )

    def _link_blobs(self, writes: t.Sequence[Write], blobs: t.Mapping[str, t.Sequence[BlobReference]]) -> None:
        unlinked: t.Set[str] = set()
        for write in writes:
            unlinked |= self._blob_cids.pop(_get_path(write), frozenset())
        for path, references in blobs.items():
            if references:
                self._blob_cids[path] = frozenset(reference.cid for reference in references)

        for cid in unlinked:
            if not self._is_linked(cid):
                self._blobs.pop(cid, None)

    def _is_linked(self, cid: str) -> bool:
        return any(cid in cids for cids in self._blob_cids.values())
