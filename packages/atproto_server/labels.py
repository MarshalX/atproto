"""Labelers."""

import itertools
import threading
import typing as t
from datetime import datetime, timezone

import typing_extensions as te
from atproto_client import models
from atproto_client.models.data_model import to_data_model
from atproto_core._effects import Flow, run_flow, run_flow_async
from atproto_core._sqlite import Database
from atproto_core.cbor import decode_dag, encode_dag
from atproto_core.uri.space import is_did
from atproto_crypto.did import private_key_to_did_key

from atproto_server._calls import call_application, get_store_kind, is_async_callable
from atproto_server._tail import DEFAULT_POLL_INTERVAL, AsyncTail, Range, Tail
from atproto_server._validation import STRICT_CONTEXT
from atproto_server.async_server import AsyncXrpcRouter
from atproto_server.auth.service import AsyncServiceAuth, ServiceAuth, ServiceCredentials
from atproto_server.context import Context
from atproto_server.exceptions import InvalidRequestError
from atproto_server.label_signatures import LABEL_KEY_ID, sign_label, verify_label
from atproto_server.routing import check_handler_arguments
from atproto_server.server import XrpcRouter
from atproto_server.well_known import DidService, _get_did_routes

if t.TYPE_CHECKING:
    import os
    import sqlite3

    from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

__all__ = [
    'AnyLabelStore',
    'AsyncLabelStore',
    'AsyncLabeler',
    'AsyncLabelerAuth',
    'LabelStore',
    'Labeler',
    'LabelerAuth',
    'MemoryLabelStore',
    'SQLiteLabelStore',
    'StoredLabel',
    'sign_label',
    'verify_label',
]

Label: te.TypeAlias = models.ComAtprotoLabelDefs.Label
Report: te.TypeAlias = models.ComAtprotoModerationCreateReport.Data

ReportHandler: te.TypeAlias = t.Callable[[Report, Context[ServiceCredentials]], int]
AsyncReportHandler: te.TypeAlias = t.Callable[[Report, Context[ServiceCredentials]], t.Union[int, t.Awaitable[int]]]

_SyncHandlerT = t.TypeVar('_SyncHandlerT', bound=ReportHandler)
_AsyncHandlerT = t.TypeVar('_AsyncHandlerT', bound=AsyncReportHandler)

_QueryParams: te.TypeAlias = models.ComAtprotoLabelQueryLabels.ServerParams
_QueryResponse: te.TypeAlias = models.ComAtprotoLabelQueryLabels.Response
_SubscribeParams: te.TypeAlias = models.ComAtprotoLabelSubscribeLabels.ServerParams
_SubscribeMessage: te.TypeAlias = models.ComAtprotoLabelSubscribeLabels.Message
_ReportResponse: te.TypeAlias = models.ComAtprotoModerationCreateReport.Response

_SERVICE: t.Final = DidService('#atproto_labeler', 'AtprotoLabeler')

_PAGE_LENGTH: t.Final = 250
_MAX_URIS: t.Final = 500
_MAX_PREFIXES: t.Final = 50
_MAX_CURSOR_LENGTH: t.Final = 18
_WILDCARD: t.Final = '*'

_SQLITE_SCHEMA: t.Final = (
    """
    CREATE TABLE label (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        uri TEXT NOT NULL,
        cid TEXT NOT NULL,
        val TEXT NOT NULL,
        payload BLOB NOT NULL,
        UNIQUE (uri, cid, val)
    )
    """,
)
_SQLITE_VERSION: t.Final = 1

_LAST_CHARACTER: t.Final = '\U0010ffff'
_BROAD_PREFIX_MATCHES: t.Final = 5_000


class StoredLabel(t.NamedTuple):
    """Label as a store keeps it.

    Attributes:
        seq: Sequence number.
        payload: Encoded label.
    """

    seq: int
    payload: bytes


class LabelStore(t.Protocol):
    """Storage of a :class:`Labeler`.

    It holds one label for each URI, CID and value, which is the current one. A label that replaces another gets
    a new sequence number. A label must not become visible before the ones with lower numbers, or subscribers miss them:
    :class:`atproto_server.events.EventStore` shows how to number rows in PostgreSQL.
    """

    def save(self, uri: str, cid: str, val: str, payload: bytes) -> int:
        """Store a label instead of the one with the same URI, CID and value, and return its sequence number.

        The CID is empty for a label that has none.
        """
        ...

    def query(
        self, uris: t.Sequence[str], prefixes: t.Sequence[str], after: int, limit: int
    ) -> t.Sequence[StoredLabel]:
        """Get labels whose URI is one of ``uris`` or starts with one of ``prefixes``.

        They are ordered by number, begin after the given one and are as many as the limit if there are enough.
        An empty prefix matches every label.
        """
        ...

    def get_last(self) -> int:
        """Get the number of the last label, or 0 if there are none."""
        ...


class AsyncLabelStore(t.Protocol):
    """Storage of an :class:`AsyncLabeler`. The rules are those of :class:`LabelStore`."""

    async def save(self, uri: str, cid: str, val: str, payload: bytes) -> int:
        """Store a label instead of the one with the same URI, CID and value, and return its sequence number."""
        ...

    async def query(
        self, uris: t.Sequence[str], prefixes: t.Sequence[str], after: int, limit: int
    ) -> t.Sequence[StoredLabel]:
        """Get labels whose URI is one of ``uris`` or starts with one of ``prefixes``."""
        ...

    async def get_last(self) -> int:
        """Get the number of the last label, or 0 if there are none."""
        ...


AnyLabelStore = t.Union[LabelStore, AsyncLabelStore]


class MemoryLabelStore:
    """Labels in the memory of one process, for tests. They are lost when it ends."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._labels: t.Dict[t.Tuple[str, str, str], StoredLabel] = {}
        self._last = 0

    def save(self, uri: str, cid: str, val: str, payload: bytes) -> int:
        """Store a label instead of the one with the same URI, CID and value, and return its sequence number."""
        key = (uri, cid, val)
        with self._lock:
            self._last += 1
            # insertion order is the order of numbers
            self._labels.pop(key, None)
            self._labels[key] = StoredLabel(self._last, payload)
            return self._last

    def query(
        self, uris: t.Sequence[str], prefixes: t.Sequence[str], after: int, limit: int
    ) -> t.Sequence[StoredLabel]:
        """Get labels whose URI is one of ``uris`` or starts with one of ``prefixes``."""
        with self._lock:
            found = [
                label
                for (uri, _, _), label in self._labels.items()
                if label.seq > after and (uri in uris or uri.startswith(tuple(prefixes)))
            ]
            return found[:limit]

    def get_last(self) -> int:
        """Get the number of the last label, or 0 if there are none."""
        with self._lock:
            return self._last


class SQLiteLabelStore:
    """Labels in a SQLite file that threads and processes of one machine share.

    Args:
        path: Path of the file. It is created on first use, readable only by its owner.
    """

    def __init__(self, path: t.Union[str, 'os.PathLike[str]']) -> None:
        self._database = Database(path, _SQLITE_SCHEMA, _SQLITE_VERSION)

    def save(self, uri: str, cid: str, val: str, payload: bytes) -> int:
        """Store a label instead of the one with the same URI, CID and value, and return its sequence number."""
        with self._database.write() as connection:
            statement = 'INSERT OR REPLACE INTO label (uri, cid, val, payload) VALUES (?, ?, ?, ?)'
            return t.cast('int', connection.execute(statement, (uri, cid, val, payload)).lastrowid)

    def query(
        self, uris: t.Sequence[str], prefixes: t.Sequence[str], after: int, limit: int
    ) -> t.Sequence[StoredLabel]:
        """Get labels whose URI is one of ``uris`` or starts with one of ``prefixes``."""
        with self._database.connect() as connection:
            source, arguments = _get_source(connection, uris, prefixes)
            statement = f'SELECT seq, payload FROM {source} ORDER BY seq LIMIT ?'  # noqa: S608
            rows = connection.execute(statement, (after, *arguments, limit))
            return [StoredLabel(seq, payload) for seq, payload in rows]

    def get_last(self) -> int:
        """Get the number of the last label, or 0 if there are none."""
        with self._database.connect() as connection:
            last: int = connection.execute('SELECT coalesce(max(seq), 0) FROM label').fetchone()[0]
            return last

    def close(self) -> None:
        """Close the file. It opens again on the next use."""
        self._database.close()


def _get_source(
    connection: 'sqlite3.Connection', uris: t.Sequence[str], prefixes: t.Sequence[str]
) -> t.Tuple[str, t.List[str]]:
    """Choose between the index on URIs and a scan in the order of the numbers.

    The first value to bind is the number, and the returned ones follow it.
    """
    if '' in prefixes:
        return 'label WHERE seq > ?', []

    ranges = [(prefix, prefix + _LAST_CHARACTER) for prefix in prefixes]
    conditions = [f'uri IN ({", ".join("?" * len(uris))})'] + ['uri >= ? AND uri < ?'] * len(ranges)
    arguments = [*uris, *itertools.chain.from_iterable(ranges)]

    # the index loses the order, so every page would sort all the matches of a broad prefix
    if any(_is_broad(connection, bounds) for bounds in ranges):
        return f'label NOT INDEXED WHERE seq > ? AND ({" OR ".join(conditions)})', arguments

    matches = ' UNION '.join(f'SELECT seq FROM label WHERE {condition}' for condition in conditions)  # noqa: S608
    # the plus keeps SQLite from scanning all the numbers instead of looking up the matches
    return f'label WHERE +seq > ? AND seq IN ({matches})', arguments


def _is_broad(connection: 'sqlite3.Connection', bounds: t.Tuple[str, str]) -> bool:
    statement = 'SELECT 1 FROM label WHERE uri >= ? AND uri < ? LIMIT 1 OFFSET ?'
    return connection.execute(statement, (*bounds, _BROAD_PREFIX_MATCHES)).fetchone() is not None


class _SavedLabel(t.NamedTuple):
    stored: StoredLabel
    label: Label


class _Core:
    """What labelers of both kinds do."""

    def __init__(self, did: str, signing_key: 'EllipticCurvePrivateKey', store: AnyLabelStore) -> None:
        if not is_did(did):
            raise ValueError(f'{did!r} is not a DID')

        self.did = did
        self.did_key = private_key_to_did_key(signing_key)
        self._signing_key = signing_key
        self._store = store
        self._is_async = get_store_kind(store, MemoryLabelStore)

    def create_flow(
        self, uri: str, val: str, cid: t.Optional[str], expires_at: t.Optional[datetime]
    ) -> Flow[_SavedLabel]:
        exp = None if expires_at is None else _format_time(expires_at)
        return (yield from self._save_flow({'uri': uri, 'val': val, 'cid': cid, 'exp': exp}))

    def negate_flow(self, uri: str, val: str, cid: t.Optional[str]) -> Flow[t.List[_SavedLabel]]:
        cids = [cid] if cid is not None else (yield from self._find_active_cids_flow(uri, val))

        saved: t.List[_SavedLabel] = []
        for version in cids or [None]:
            saved.append((yield from self._save_flow({'uri': uri, 'val': val, 'cid': version, 'neg': True})))

        return saved

    def query_flow(self, params: _QueryParams) -> Flow[_QueryResponse]:
        uris, prefixes = _parse_patterns(params.uri_patterns)
        after = _parse_cursor(params.cursor)
        if params.sources and self.did not in params.sources:
            return models.ComAtprotoLabelQueryLabels.Response(labels=[])

        found = yield from self._query_flow(uris, prefixes, after, params.limit)
        cursor = str(found[-1].seq) if found else None
        return models.ComAtprotoLabelQueryLabels.Response(labels=[self._load(item) for item in found], cursor=cursor)

    def read_flow(self, after: int) -> Flow[t.Sequence[StoredLabel]]:
        return (yield from self._query_flow([], [''], after, _PAGE_LENGTH))

    def get_range_flow(self) -> Flow[Range]:
        last: int = yield from call_application(self._store.get_last, is_async=self._is_async)
        # labels are replaced and never deleted, so no cursor is too old
        return Range(1, last)

    def create_message(self, item: StoredLabel) -> _SubscribeMessage:
        return models.ComAtprotoLabelSubscribeLabels.Labels(seq=item.seq, labels=[self._load(item)])

    def _find_active_cids_flow(self, uri: str, val: str) -> Flow[t.List[t.Optional[str]]]:
        cids: t.List[t.Optional[str]] = []
        after = 0
        while True:
            found = yield from self._query_flow([uri], [], after, _PAGE_LENGTH)
            if not found:
                return cids

            labels = map(self._load, found)
            cids.extend(label.cid for label in labels if label.val == val and _is_active(label))
            after = found[-1].seq

    def _query_flow(
        self, uris: t.Sequence[str], prefixes: t.Sequence[str], after: int, limit: int
    ) -> Flow[t.Sequence[StoredLabel]]:
        found: t.Sequence[StoredLabel] = yield from call_application(
            self._store.query, uris, prefixes, after, limit, is_async=self._is_async
        )
        return found

    def _save_flow(self, fields: t.Mapping[str, t.Any]) -> Flow[_SavedLabel]:
        if not fields['val']:
            raise ValueError('The value of a label is empty')

        values = {**fields, 'src': self.did, 'cts': _format_time(datetime.now(timezone.utc))}
        unsigned = models.ComAtprotoLabelDefs.Label.model_validate(values, context=dict(STRICT_CONTEXT))
        label = sign_label(unsigned, self._signing_key)

        payload = encode_dag({'key': self.did_key, 'label': to_data_model(label)})
        seq: int = yield from call_application(
            self._store.save, label.uri, label.cid or '', label.val, payload, is_async=self._is_async
        )
        return _SavedLabel(StoredLabel(seq, payload), label)

    def _load(self, item: StoredLabel) -> Label:
        payload = decode_dag(item.payload)
        label = models.ComAtprotoLabelDefs.Label.model_validate(payload['label'])
        # the DID document has one key, so labels follow it when it is rotated
        return label if payload['key'] == self.did_key else sign_label(label, self._signing_key)


def _format_time(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError('The time has no time zone')

    return value.astimezone(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def _is_active(label: Label) -> bool:
    if label.neg:
        return False

    return label.exp is None or label.exp > _format_time(datetime.now(timezone.utc))


def _parse_patterns(patterns: t.Sequence[str]) -> t.Tuple[t.List[str], t.List[str]]:
    """Split patterns into whole URIs and prefixes."""
    uris: t.Set[str] = set()
    prefixes: t.Set[str] = set()
    for pattern in patterns:
        prefix, wildcard, rest = pattern.partition(_WILDCARD)
        if rest:
            raise InvalidRequestError('Only the end of a URI pattern may be *')

        (prefixes if wildcard else uris).add(prefix)

    if '' in prefixes:
        return [], ['']
    if len(uris) > _MAX_URIS or len(prefixes) > _MAX_PREFIXES:
        raise InvalidRequestError(f'At most {_MAX_URIS} URIs and {_MAX_PREFIXES} prefixes are allowed')

    return sorted(uris), sorted(prefixes)


def _parse_cursor(cursor: t.Optional[str]) -> int:
    if cursor is None:
        return 0
    if not (cursor.isascii() and cursor.isdigit() and len(cursor) <= _MAX_CURSOR_LENGTH):
        raise InvalidRequestError('Invalid cursor')

    return int(cursor)


def _create_report_response(report: Report, report_id: int, ctx: Context[ServiceCredentials]) -> _ReportResponse:
    return models.ComAtprotoModerationCreateReport.Response(
        id=report_id,
        created_at=_format_time(datetime.now(timezone.utc)),
        reason_type=report.reason_type,
        reason=report.reason,
        reported_by=ctx.auth.did,
        subject=report.subject,
    )


def _get_audiences(did: str) -> t.List[str]:
    return [did, f'{did}{_SERVICE.id}']


class LabelerAuth(ServiceAuth):
    """Accepts the tokens that reporters send.

    Args:
        did: DID of the labeler.
        resolver: DID resolver, such as :attr:`atproto.IdResolver.did`. By default, documents are cached in memory.
    """

    def __init__(self, did: str, *, resolver: t.Optional['BaseResolver'] = None) -> None:
        super().__init__(_get_audiences(did), resolver=resolver)


class AsyncLabelerAuth(AsyncServiceAuth):
    """Accepts the tokens that reporters send.

    Args:
        did: DID of the labeler.
        resolver: DID resolver, such as :attr:`atproto.AsyncIdResolver.did`. By default, documents are cached in memory.
    """

    def __init__(self, did: str, *, resolver: t.Optional['AsyncBaseResolver'] = None) -> None:
        super().__init__(_get_audiences(did), resolver=resolver)


class Labeler(XrpcRouter[None]):
    """Router that serves labels. Include it in :class:`XrpcServer`.

    It answers ``queryLabels``, ``subscribeLabels`` and, for a ``did:web``, ``/.well-known/did.json``. Both methods
    are public and return every current label, also one that is negated or expired.

    Args:
        did: DID of the labeler.
        signing_key: P-256 or secp256k1 private key. The DID document has its public key as ``#atproto_label``.
            After a change of the key, stored labels are served with new signatures.
        store: Where to keep the labels.
        resolver: DID resolver for reporters, such as :attr:`atproto.IdResolver.did`.
            By default, documents are cached in memory.
        did_document: Whether to serve the DID document. Turn it off to serve a :class:`DidWebDocument` of your own.
        poll_interval: Seconds between checks for labels of other processes. Those of this process arrive at once.

    Raises:
        :class:`ValueError`: The DID is malformed.
        :class:`TypeError`: The store or the resolver is asynchronous.
    """

    def __init__(
        self,
        did: str,
        signing_key: 'EllipticCurvePrivateKey',
        store: LabelStore,
        *,
        resolver: t.Optional['BaseResolver'] = None,
        did_document: bool = True,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> None:
        if is_async_callable(store.save):
            raise TypeError(f'{type(store).__name__} is asynchronous, which needs AsyncLabeler')

        super().__init__()
        self._core = _Core(did, signing_key, store)
        self._tail: Tail[StoredLabel] = Tail(self._core, poll_interval)
        self._resolver = resolver

        self.add(models.ComAtprotoLabelQueryLabels, self._query)
        self.add(models.ComAtprotoLabelSubscribeLabels, self._subscribe)
        if did_document:
            self.http_routes.update(_get_did_routes(did, _SERVICE, {LABEL_KEY_ID: self.did_key}))

    @property
    def did_key(self) -> str:
        """Public key that the DID document must have as ``#atproto_label``."""
        return self._core.did_key

    def create(
        self, uri: str, val: str, *, cid: t.Optional[str] = None, expires_at: t.Optional[datetime] = None
    ) -> Label:
        """Sign and publish a label.

        Args:
            uri: AT URI of a record, or DID of an account.
            val: Value, such as ``spam``.
            cid: Version of the record. Without it, the label applies to every version.
            expires_at: When the label stops to apply, with a time zone.

        Raises:
            :class:`ValueError`: An argument is malformed.
        """
        saved = run_flow(self._core.create_flow(uri, val, cid, expires_at))
        self._tail.push(saved.stored)
        return saved.label

    def negate(self, uri: str, val: str, *, cid: t.Optional[str] = None) -> t.List[Label]:
        """Take a label back by publishing its negation.

        Args:
            uri: URI of the label.
            val: Value of the label.
            cid: Version of the record. Without it, the labels of all versions are negated.

        Returns:
            :obj:`list`: Published negations. There is always one, even if the label was not found.

        Raises:
            :class:`ValueError`: An argument is malformed.
        """
        saved = run_flow(self._core.negate_flow(uri, val, cid))
        for item in saved:
            self._tail.push(item.stored)

        return [item.label for item in saved]

    def create_report(self, handler: _SyncHandlerT) -> _SyncHandlerT:
        """Register the handler of reports. It takes the report and the context, and returns the ID of the report.

        ``ctx.auth.did`` is the reporter. Raise :class:`InvalidRequestError` to refuse a report.
        """
        check_handler_arguments(models.ComAtprotoModerationCreateReport.Main, handler)
        if is_async_callable(handler):
            raise TypeError('Handler of reports is asynchronous, which needs AsyncLabeler')

        def create_report(data: Report, ctx: Context[ServiceCredentials]) -> _ReportResponse:
            return _create_report_response(data, handler(data, ctx), ctx)

        self.add(
            models.ComAtprotoModerationCreateReport,
            create_report,
            auth=LabelerAuth(self._core.did, resolver=self._resolver),
        )
        return handler

    def wake(self) -> None:
        """Check for labels of other processes now. Call it on a notification of the database, from any thread."""
        self._tail.wake()

    def _query(self, params: _QueryParams, ctx: Context[None]) -> _QueryResponse:
        return run_flow(self._core.query_flow(params))

    def _subscribe(self, params: _SubscribeParams, ctx: Context[None]) -> t.Iterator[_SubscribeMessage]:
        start = self._tail.start(params.cursor)
        for item in self._tail.follow(start.position, ctx):
            yield self._core.create_message(item)


class AsyncLabeler(AsyncXrpcRouter[None]):
    """Router that serves labels. Include it in :class:`AsyncXrpcServer`.

    It answers ``queryLabels``, ``subscribeLabels`` and, for a ``did:web``, ``/.well-known/did.json``. Both methods
    are public and return every current label, also one that is negated or expired.

    Args:
        did: DID of the labeler.
        signing_key: P-256 or secp256k1 private key. The DID document has its public key as ``#atproto_label``.
            After a change of the key, stored labels are served with new signatures.
        store: Where to keep the labels. A synchronous store runs in threads.
        resolver: DID resolver for reporters, such as :attr:`atproto.AsyncIdResolver.did`.
            By default, documents are cached in memory.
        did_document: Whether to serve the DID document. Turn it off to serve a :class:`DidWebDocument` of your own.
        poll_interval: Seconds between checks for labels of other processes. Those of this process arrive at once.

    Raises:
        :class:`ValueError`: The DID is malformed.
    """

    def __init__(
        self,
        did: str,
        signing_key: 'EllipticCurvePrivateKey',
        store: AnyLabelStore,
        *,
        resolver: t.Optional['AsyncBaseResolver'] = None,
        did_document: bool = True,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> None:
        super().__init__()
        self._core = _Core(did, signing_key, store)
        self._tail: AsyncTail[StoredLabel] = AsyncTail(self._core, poll_interval)
        self._resolver = resolver

        self.add(models.ComAtprotoLabelQueryLabels, self._query)
        self.add(models.ComAtprotoLabelSubscribeLabels, self._subscribe)
        if did_document:
            self.http_routes.update(_get_did_routes(did, _SERVICE, {LABEL_KEY_ID: self.did_key}))

    @property
    def did_key(self) -> str:
        """Public key that the DID document must have as ``#atproto_label``."""
        return self._core.did_key

    async def create(
        self, uri: str, val: str, *, cid: t.Optional[str] = None, expires_at: t.Optional[datetime] = None
    ) -> Label:
        """Sign and publish a label.

        Args:
            uri: AT URI of a record, or DID of an account.
            val: Value, such as ``spam``.
            cid: Version of the record. Without it, the label applies to every version.
            expires_at: When the label stops to apply, with a time zone.

        Raises:
            :class:`ValueError`: An argument is malformed.
        """
        saved = await run_flow_async(self._core.create_flow(uri, val, cid, expires_at))
        self._tail.push(saved.stored)
        return saved.label

    async def negate(self, uri: str, val: str, *, cid: t.Optional[str] = None) -> t.List[Label]:
        """Take a label back by publishing its negation.

        Args:
            uri: URI of the label.
            val: Value of the label.
            cid: Version of the record. Without it, the labels of all versions are negated.

        Returns:
            :obj:`list`: Published negations. There is always one, even if the label was not found.

        Raises:
            :class:`ValueError`: An argument is malformed.
        """
        saved = await run_flow_async(self._core.negate_flow(uri, val, cid))
        for item in saved:
            self._tail.push(item.stored)

        return [item.label for item in saved]

    def create_report(self, handler: _AsyncHandlerT) -> _AsyncHandlerT:
        """Register the handler of reports. It takes the report and the context, and returns the ID of the report.

        ``ctx.auth.did`` is the reporter. Raise :class:`InvalidRequestError` to refuse a report.
        """
        check_handler_arguments(models.ComAtprotoModerationCreateReport.Main, handler)

        async def create_report(data: Report, ctx: Context[ServiceCredentials]) -> _ReportResponse:
            report_id: int = await run_flow_async(call_application(handler, data, ctx))
            return _create_report_response(data, report_id, ctx)

        self.add(
            models.ComAtprotoModerationCreateReport,
            create_report,
            auth=AsyncLabelerAuth(self._core.did, resolver=self._resolver),
        )
        return handler

    def wake(self) -> None:
        """Check for labels of other processes now. Call it on a notification of the database, from any thread."""
        self._tail.wake()

    async def _query(self, params: _QueryParams, ctx: Context[None]) -> _QueryResponse:
        return await run_flow_async(self._core.query_flow(params))

    async def _subscribe(
        self, params: _SubscribeParams, ctx: Context[None]
    ) -> t.AsyncGenerator[_SubscribeMessage, None]:
        start = await self._tail.start(params.cursor)
        items = self._tail.follow(start.position, ctx)
        try:
            async for item in items:
                yield self._core.create_message(item)
        finally:
            await items.aclose()
