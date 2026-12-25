import typing as t

from atproto_indexer._callables import is_async_callable
from atproto_indexer._connection import Source
from atproto_indexer._handlers import Action, Dispatcher, Handlers, OnFailure, R, RecordModule
from atproto_indexer._run import AsyncRun, Run, RunOptions
from atproto_indexer.events import AccountEvent, DeleteEvent, IdentityEvent, InvalidRecord, RecordEvent
from atproto_indexer.exceptions import IndexerError
from atproto_indexer.stats import IndexerStats

if t.TYPE_CHECKING:
    from atproto_lexicon.catalog import AsyncLexiconCatalog, LexiconCatalog
    from atproto_lexicon.validator import LexiconValidator

E = t.TypeVar('E')
RawRecord = t.Dict[str, t.Any]

_Handler = t.Callable[[E], None]
_Decorator = t.Callable[[_Handler[E]], _Handler[E]]
_AsyncHandler = t.Callable[[E], t.Awaitable[None]]
_AsyncDecorator = t.Callable[[_AsyncHandler[E]], _AsyncHandler[E]]

DEFAULT_CONCURRENCY: t.Final = 16
DEFAULT_MAX_PENDING: t.Final = 1000
DEFAULT_MAX_RETRIES: t.Final = 3
DEFAULT_RETRY_DELAY: t.Final = 1.0
DEFAULT_STOP_TIMEOUT: t.Final = 30.0

_BOTH: t.Final[t.Tuple[Action, ...]] = ('create', 'update')


class _BaseIndexer:
    def __init__(
        self,
        source: Source,
        validator: t.Union['LexiconValidator', 'LexiconCatalog', 'AsyncLexiconCatalog', None],
        options: RunOptions,
        max_retries: int,
        retry_delay: float,
        on_failure: OnFailure,
    ) -> None:
        if options.concurrency < 1 or options.max_pending < 1:
            raise ValueError('concurrency and max_pending must be positive')
        if on_failure not in ('stop', 'skip'):
            raise ValueError('on_failure must be "stop" or "skip"')

        self._source = source
        self._options = options
        self._handlers = Handlers()
        self._dispatcher = Dispatcher(self._handlers, validator, max_retries, retry_delay, on_failure)
        self._is_stop_requested = False

    @property
    def stats(self) -> IndexerStats:
        """Get the counters."""
        return self._dispatcher.counts.stats


class Indexer(_BaseIndexer):
    """Calls functions for the records and the accounts of the network.

    The events of one account are handled one at a time and in order, those of different accounts concurrently in
    threads. An event may come again after a crash or a failure, so handlers must be idempotent.

    Run one indexer for each deployment, not one for each web worker: ``atp indexer run module:indexer``.

    Example:
        >>> indexer = Indexer(VerifiedFirehose(SQLiteSyncState('sync.db')))
        >>> @indexer.on(models.AppBskyFeedPost)
        ... def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
        ...     db.upsert(event.uri, event.record.text)
        >>> @indexer.on_delete(models.AppBskyFeedPost)
        ... def drop_post(event: DeleteEvent) -> None:
        ...     db.delete(event.uri)
        >>> indexer.run()

    Args:
        source: Where events come from: :class:`VerifiedFirehose`, :class:`TapSource` or :class:`JetstreamSource`.
        validator: Checks records of collections that are registered by NSID. Without it they are not checked. A catalog
            must be able to resolve their lexicons: otherwise it counts as a failure of the handler.
        concurrency: Number of accounts whose events are handled at a time.
        max_pending: Number of events to read ahead of the handlers.
        max_retries: Number of times to call a handler again after an exception.
        retry_delay: Seconds before the first retry. Each next one waits twice as long.
        on_failure: What to do when a handler still fails: ``stop`` the indexer, which raises :class:`HandlerError`, or
            ``skip`` the handler for this event, which loses the event for it.
        stop_timeout: Seconds that running handlers have to end after a stop.

    Raises:
        :class:`ValueError`: A setting is out of range.
    """

    def __init__(
        self,
        source: Source,
        *,
        validator: t.Union['LexiconValidator', 'LexiconCatalog', None] = None,
        concurrency: int = DEFAULT_CONCURRENCY,
        max_pending: int = DEFAULT_MAX_PENDING,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
        on_failure: OnFailure = 'stop',
        stop_timeout: float = DEFAULT_STOP_TIMEOUT,
    ) -> None:
        options = RunOptions(concurrency, max_pending, stop_timeout)
        super().__init__(source, validator, options, max_retries, retry_delay, on_failure)
        self._run: t.Optional[Run] = None

    @t.overload
    def on(self, record: RecordModule[R], *, actions: t.Sequence[Action] = _BOTH) -> _Decorator[RecordEvent[R]]: ...

    @t.overload
    def on(self, record: str, *, actions: t.Sequence[Action] = _BOTH) -> _Decorator[RecordEvent[RawRecord]]: ...

    def on(self, record: t.Any, *, actions: t.Sequence[Action] = _BOTH) -> _Decorator[t.Any]:
        """Register a handler of created and updated records.

        Args:
            record: Generated module of the record, or the NSID of its collection, which gives the record as a
                dictionary.
            actions: Which of the two to handle.

        Raises:
            :class:`TypeError`: The module has no record, or the handler is asynchronous.
            :class:`ValueError`: ``actions`` has something else, or the collection has a handler with another model.
        """

        def decorate(handler: _Handler[t.Any]) -> _Handler[t.Any]:
            self._handlers.add_record(record, actions, self._check(handler))
            return handler

        return decorate

    def on_delete(self, record: t.Union[RecordModule[t.Any], str]) -> _Decorator[DeleteEvent]:
        """Register a handler of deleted records. ``record`` is as in :meth:`on`."""

        def decorate(handler: _Handler[DeleteEvent]) -> _Handler[DeleteEvent]:
            self._handlers.add_delete(record, self._check(handler))
            return handler

        return decorate

    def on_identity(self, handler: _Handler[IdentityEvent]) -> _Handler[IdentityEvent]:
        """Register a handler of changed DID documents and handles."""
        self._handlers.add_other(IdentityEvent, self._check(handler))
        return handler

    def on_account(self, handler: _Handler[AccountEvent]) -> _Handler[AccountEvent]:
        """Register a handler of accounts that become active or inactive.

        A deleted account has no events of its records, so delete them here.
        """
        self._handlers.add_other(AccountEvent, self._check(handler))
        return handler

    def on_invalid(self, handler: _Handler[InvalidRecord]) -> _Handler[InvalidRecord]:
        """Register a handler of records that do not match their lexicon. Without one they are only counted."""
        self._handlers.add_other(InvalidRecord, self._check(handler))
        return handler

    @staticmethod
    def _check(handler: _Handler[E]) -> _Handler[E]:
        if is_async_callable(handler):
            raise TypeError('Indexer needs handlers that are not asynchronous')

        return handler

    def run(self) -> None:
        """Handle events until :meth:`stop` is called.

        Raises:
            :class:`HandlerError`: A handler failed on every attempt.
            :class:`IndexerError`: The indexer runs already.
            :class:`atproto_core.exceptions.AtProtocolError`: The server refused the connection for good.
        """
        if self._run is not None:
            raise IndexerError('The indexer runs already')

        self._run = Run(self._source.connect(self._handlers.collections), self._dispatcher, self._options)
        try:
            if not self._is_stop_requested:
                self._run.run()
        finally:
            self._run = None
            self._is_stop_requested = False

    def stop(self) -> None:
        """Make :meth:`run` return after the running handlers. May be called from any thread and signal handler.

        If the indexer does not run yet, the next :meth:`run` returns at once.
        """
        self._is_stop_requested = True
        run = self._run
        if run is not None:
            run.request_stop()


class AsyncIndexer(_BaseIndexer):
    """Asynchronous counterpart of :class:`Indexer`, with the same arguments. Handlers are coroutine functions.

    Example:
        >>> indexer = AsyncIndexer(VerifiedFirehose(SQLiteSyncState('sync.db')))
        >>> @indexer.on(models.AppBskyFeedPost)
        ... async def save_post(event: RecordEvent[models.AppBskyFeedPost.Record]) -> None:
        ...     await db.upsert(event.uri, event.record.text)

        A server with a single process can host it:

        >>> @server.lifespan
        ... async def run_indexer():
        ...     task = asyncio.create_task(indexer.run())
        ...     yield
        ...     indexer.stop()
        ...     await task

    Args:
        source: See :class:`Indexer`.
        validator: See :class:`Indexer`.
        concurrency: See :class:`Indexer`.
        max_pending: See :class:`Indexer`.
        max_retries: See :class:`Indexer`.
        retry_delay: See :class:`Indexer`.
        on_failure: See :class:`Indexer`.
        stop_timeout: Seconds after a stop before running handlers are cancelled.

    Raises:
        :class:`ValueError`: A setting is out of range.
    """

    def __init__(
        self,
        source: Source,
        *,
        validator: t.Union['LexiconValidator', 'AsyncLexiconCatalog', None] = None,
        concurrency: int = DEFAULT_CONCURRENCY,
        max_pending: int = DEFAULT_MAX_PENDING,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
        on_failure: OnFailure = 'stop',
        stop_timeout: float = DEFAULT_STOP_TIMEOUT,
    ) -> None:
        options = RunOptions(concurrency, max_pending, stop_timeout)
        super().__init__(source, validator, options, max_retries, retry_delay, on_failure)
        self._run: t.Optional[AsyncRun] = None

    @t.overload
    def on(
        self, record: RecordModule[R], *, actions: t.Sequence[Action] = _BOTH
    ) -> _AsyncDecorator[RecordEvent[R]]: ...

    @t.overload
    def on(self, record: str, *, actions: t.Sequence[Action] = _BOTH) -> _AsyncDecorator[RecordEvent[RawRecord]]: ...

    def on(self, record: t.Any, *, actions: t.Sequence[Action] = _BOTH) -> _AsyncDecorator[t.Any]:
        """Register a handler of created and updated records. See :meth:`Indexer.on`."""

        def decorate(handler: _AsyncHandler[t.Any]) -> _AsyncHandler[t.Any]:
            self._handlers.add_record(record, actions, self._check(handler))
            return handler

        return decorate

    def on_delete(self, record: t.Union[RecordModule[t.Any], str]) -> _AsyncDecorator[DeleteEvent]:
        """Register a handler of deleted records. See :meth:`Indexer.on_delete`."""

        def decorate(handler: _AsyncHandler[DeleteEvent]) -> _AsyncHandler[DeleteEvent]:
            self._handlers.add_delete(record, self._check(handler))
            return handler

        return decorate

    def on_identity(self, handler: _AsyncHandler[IdentityEvent]) -> _AsyncHandler[IdentityEvent]:
        """Register a handler of changed DID documents and handles."""
        self._handlers.add_other(IdentityEvent, self._check(handler))
        return handler

    def on_account(self, handler: _AsyncHandler[AccountEvent]) -> _AsyncHandler[AccountEvent]:
        """Register a handler of accounts that become active or inactive. See :meth:`Indexer.on_account`."""
        self._handlers.add_other(AccountEvent, self._check(handler))
        return handler

    def on_invalid(self, handler: _AsyncHandler[InvalidRecord]) -> _AsyncHandler[InvalidRecord]:
        """Register a handler of records that do not match their lexicon. Without one they are only counted."""
        self._handlers.add_other(InvalidRecord, self._check(handler))
        return handler

    @staticmethod
    def _check(handler: _AsyncHandler[E]) -> _AsyncHandler[E]:
        if not is_async_callable(handler):
            raise TypeError('AsyncIndexer needs asynchronous handlers')

        return handler

    async def run(self) -> None:
        """Handle events until :meth:`stop` is called. Cancelling it also cancels running handlers.

        Raises:
            :class:`HandlerError`: A handler failed on every attempt.
            :class:`IndexerError`: The indexer runs already.
            :class:`atproto_core.exceptions.AtProtocolError`: The server refused the connection for good.
        """
        if self._run is not None:
            raise IndexerError('The indexer runs already')

        self._run = AsyncRun(self._source.connect_async(self._handlers.collections), self._dispatcher, self._options)
        try:
            if not self._is_stop_requested:
                await self._run.run()
        finally:
            self._run = None
            self._is_stop_requested = False

    def stop(self) -> None:
        """Make :meth:`run` return after the running handlers. Call it in the event loop. See :meth:`Indexer.stop`."""
        self._is_stop_requested = True
        if self._run is not None:
            self._run.request_stop()
