"""Indexing the network: typed handlers for the events of a relay, Tap, or Jetstream."""

import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_indexer.events import AccountEvent, DeleteEvent, IdentityEvent, InvalidRecord, RecordEvent
    from atproto_indexer.exceptions import HandlerError, IndexerError, TapError
    from atproto_indexer.firehose import VerifiedFirehose
    from atproto_indexer.indexer import AsyncIndexer, Indexer
    from atproto_indexer.jetstream import JetstreamSource
    from atproto_indexer.stats import IndexerStats
    from atproto_indexer.tap import TapSource

__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_indexer.events': ('AccountEvent', 'DeleteEvent', 'IdentityEvent', 'InvalidRecord', 'RecordEvent'),
        'atproto_indexer.exceptions': ('HandlerError', 'IndexerError', 'TapError'),
        'atproto_indexer.firehose': ('VerifiedFirehose',),
        'atproto_indexer.indexer': ('AsyncIndexer', 'Indexer'),
        'atproto_indexer.jetstream': ('JetstreamSource',),
        'atproto_indexer.stats': ('IndexerStats',),
        'atproto_indexer.tap': ('TapSource',),
    },
)

__all__ = [
    'AccountEvent',
    'AsyncIndexer',
    'DeleteEvent',
    'HandlerError',
    'IdentityEvent',
    'Indexer',
    'IndexerError',
    'IndexerStats',
    'InvalidRecord',
    'JetstreamSource',
    'RecordEvent',
    'TapError',
    'TapSource',
    'VerifiedFirehose',
]
