import asyncio
import threading
import typing as t
from collections import Counter
from dataclasses import dataclass, field

import typing_extensions as te
from atproto_client.models.base import RecordModelBase
from atproto_core._effects import YIELD, Flow, call
from atproto_lexicon.exceptions import LexiconNotFoundError, LexiconValidationError
from atproto_repo.sync.events import RecordEvent as RawRecordEvent
from atproto_repo.sync.events import RepoEvent
from pydantic import ValidationError

from atproto_indexer._connection import StoppedError, StopSignal, logger
from atproto_indexer.events import DeleteEvent, InvalidRecord, RecordEvent
from atproto_indexer.exceptions import HandlerError, describe
from atproto_indexer.stats import IndexerStats

if t.TYPE_CHECKING:
    from atproto_lexicon.catalog import AsyncLexiconCatalog, LexiconCatalog
    from atproto_lexicon.validator import LexiconValidator

T = t.TypeVar('T')
R = t.TypeVar('R', bound=RecordModelBase)

Action = t.Literal['create', 'update']
OnFailure = t.Literal['stop', 'skip']

_ACTIONS: t.Final = frozenset({'create', 'update'})
_STRICT_CONTEXT: t.Final = {'strict_string_format': True, 'strict_lexicon': True}

# handlers may also exit, or await something that is cancelled
_FAILURES: t.Final = (Exception, asyncio.CancelledError, SystemExit)

_Handler = t.Callable[[t.Any], object]


class RecordModule(te.Protocol[R]):
    """Generated module of a record, such as ``models.AppBskyFeedPost``."""

    Record: t.Type[R]


@dataclass(frozen=True)
class _RecordHandler:
    function: _Handler
    actions: t.FrozenSet[str]


@dataclass
class _Collection:
    model: t.Optional[t.Type[RecordModelBase]]
    handlers: t.List[_RecordHandler] = field(default_factory=list)


def _get_model(record: t.Union[RecordModule[t.Any], str]) -> t.Tuple[str, t.Optional[t.Type[RecordModelBase]]]:
    if isinstance(record, str):
        return record, None

    model: t.Optional[t.Type[RecordModelBase]] = getattr(record, 'Record', None)
    if model is None:
        raise TypeError(f'{record!r} has no Record')

    nsid: str = model.model_fields['py_type'].default
    return nsid, model


class Handlers:
    """Functions of the application and what each of them handles."""

    def __init__(self) -> None:
        self._collections: t.Dict[str, _Collection] = {}
        self._deletes: t.Dict[str, t.List[_Handler]] = {}
        self._others: t.Dict[t.Type[object], t.List[_Handler]] = {}

    @property
    def collections(self) -> t.FrozenSet[str]:
        return frozenset({*self._collections, *self._deletes})

    def add_record(
        self, record: t.Union[RecordModule[t.Any], str], actions: t.Sequence[str], function: _Handler
    ) -> None:
        if isinstance(actions, str) or not actions or not _ACTIONS.issuperset(actions):
            raise ValueError('actions must be a sequence of "create" and "update"')

        nsid, model = _get_model(record)
        collection = self._collections.setdefault(nsid, _Collection(model))
        if collection.model is not model:
            raise ValueError(f'{nsid} has handlers with another model')

        collection.handlers.append(_RecordHandler(function, frozenset(actions)))

    def add_delete(self, record: t.Union[RecordModule[t.Any], str], function: _Handler) -> None:
        nsid, _ = _get_model(record)
        self._deletes.setdefault(nsid, []).append(function)

    def add_other(self, event_type: t.Type[object], function: _Handler) -> None:
        self._others.setdefault(event_type, []).append(function)

    def get_others(self, event: object) -> t.List[_Handler]:
        return self._others.get(type(event), [])

    def get_deletes(self, collection: str) -> t.List[_Handler]:
        return self._deletes.get(collection, [])

    def get_records(self, collection: str, action: str) -> t.List[_Handler]:
        found = self._collections.get(collection)
        return [] if found is None else [item.function for item in found.handlers if action in item.actions]

    def get_model(self, collection: str) -> t.Optional[t.Type[RecordModelBase]]:
        return self._collections[collection].model


class Counts:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts: t.Counter[str] = Counter()

    def add(self, name: str) -> None:
        with self._lock:
            self._counts[name] += 1

    @property
    def stats(self) -> IndexerStats:
        with self._lock:
            return IndexerStats(**self._counts)


class Dispatcher:
    """Validates events and calls the handlers.

    Args:
        handlers: Functions to call.
        validator: Checks records that have no model.
        max_retries: Attempts after the first one.
        retry_delay: Seconds before the first retry. Each next one waits twice as long.
        on_failure: What to do when no attempt is left.
    """

    def __init__(
        self,
        handlers: Handlers,
        validator: t.Union['LexiconValidator', 'LexiconCatalog', 'AsyncLexiconCatalog', None],
        max_retries: int,
        retry_delay: float,
        on_failure: OnFailure,
    ) -> None:
        self._handlers = handlers
        self._validator = validator
        self._delays = [retry_delay * 2**attempt for attempt in range(max_retries)]
        self._on_failure: OnFailure = on_failure
        self.counts = Counts()

    def handle_flow(self, events: t.Iterable[RepoEvent], stop: StopSignal) -> Flow[None]:
        """Handle events one after another.

        Args:
            events: Events to handle.
            stop: Tells when the indexer stops.

        Raises:
            :class:`HandlerError`: A handler failed and must not be skipped.
            :class:`StoppedError`: The indexer stops before the last event or the next attempt.
        """
        for number, event in enumerate(events):
            if number:
                yield YIELD
            if number and stop.is_set():
                raise StoppedError

            if isinstance(event, RawRecordEvent):
                yield from self._handle_record_flow(event, stop)
            else:
                yield from self._call_flow(self._handlers.get_others(event), event, event, stop)

    def _handle_record_flow(self, event: RawRecordEvent, stop: StopSignal) -> Flow[None]:
        if event.action == 'delete':
            deleted = DeleteEvent(event.did, event.rev, event.collection, event.rkey, event.live)
            yield from self._call_flow(self._handlers.get_deletes(event.collection), deleted, event, stop)
            return

        functions = self._handlers.get_records(event.collection, event.action)
        if not functions:
            return

        action = event.action
        raw = event.record
        parsed: t.Union[RecordEvent[object], InvalidRecord, None] = yield from self._retry_flow(
            lambda: self._parse_flow(event, action, raw), event, stop
        )
        if isinstance(parsed, InvalidRecord):
            self.counts.add('invalid')
            functions = self._handlers.get_others(parsed)
        if parsed is not None:
            yield from self._call_flow(functions, parsed, event, stop)

    def _parse_flow(
        self, event: RawRecordEvent, action: Action, raw: t.Optional[t.Dict[str, t.Any]]
    ) -> Flow[t.Union[RecordEvent[object], InvalidRecord]]:
        place = (event.did, event.rev, event.collection, event.rkey, action)
        try:
            record = yield from self._validate_flow(event, raw)
        except (LexiconValidationError, ValidationError, RecursionError) as e:
            return InvalidRecord(*place, record=raw, error=e, cid=event.cid, live=event.live)

        return RecordEvent(*place, record=record, cid=event.cid, live=event.live)

    def _validate_flow(self, event: RawRecordEvent, raw: t.Optional[t.Dict[str, t.Any]]) -> Flow[object]:
        if raw is None:
            raise LexiconValidationError('could not be decoded')
        if raw.get('$type') != event.collection:
            raise LexiconValidationError('is not the collection of the record', '$type')

        model = self._handlers.get_model(event.collection)
        if model is not None:
            return model.model_validate(raw, context=_STRICT_CONTEXT)

        if self._validator is not None:
            status: object = yield call(self._validator.validate_record, raw, rkey=event.rkey)
            if status == 'unknown':
                raise LexiconNotFoundError(f'Lexicon of {event.collection} is not available')

        return raw

    def _call_flow(
        self, functions: t.List[_Handler], argument: object, event: RepoEvent, stop: StopSignal
    ) -> Flow[None]:
        for function in functions:
            yield from self._retry_flow(lambda function=function: _call_handler_flow(function, argument), event, stop)

        if functions:
            self.counts.add('handled')

    def _retry_flow(self, attempt: t.Callable[[], Flow[T]], event: RepoEvent, stop: StopSignal) -> Flow[t.Optional[T]]:
        for delay in self._delays:
            try:
                return (yield from attempt())
            except _FAILURES as e:
                _raise_if_stopping(e, stop)
                logger.warning('Could not handle %s, the next attempt is in %s s: %r', describe(event), delay, e)

            self.counts.add('retried')
            is_stopped: object = yield call(stop.wait, delay)
            if is_stopped:
                raise StoppedError

        try:
            return (yield from attempt())
        except _FAILURES as e:
            _raise_if_stopping(e, stop)
            if self._on_failure == 'stop':
                raise HandlerError(event) from e

            logger.exception('Skipped %s', describe(event))
            self.counts.add('skipped')
            return None


def _raise_if_stopping(error: BaseException, stop: StopSignal) -> None:
    if stop.is_set() and not isinstance(error, Exception):
        raise StoppedError from error


def _call_handler_flow(function: _Handler, argument: object) -> Flow[None]:
    yield call(function, argument)
