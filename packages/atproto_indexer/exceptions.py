import typing as t

from atproto_core.exceptions import AtProtocolError

if t.TYPE_CHECKING:
    from atproto_repo.sync.events import RepoEvent


class IndexerError(AtProtocolError):
    """Base exception for indexer errors."""


class HandlerError(IndexerError):
    """A handler failed on every attempt. Its last exception is the cause.

    Attributes:
        event: Event that was not handled.
    """

    def __init__(self, event: 'RepoEvent') -> None:
        super().__init__(f'Could not handle {describe(event)}')
        self.event = event


class TapError(IndexerError):
    """The connection to Tap failed for good, for example because the password is wrong."""


def describe(event: 'RepoEvent') -> str:
    """Name an event without its content."""
    uri: t.Optional[str] = getattr(event, 'uri', None)
    return f'{type(event).__name__} of {uri or event.did}'
