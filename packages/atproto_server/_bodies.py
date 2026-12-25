"""Closing of the response bodies that are not sent."""

import functools
import threading
import typing as t
from collections import abc

from atproto_client.models.dot_dict import DotDict
from pydantic import BaseModel

from atproto_server.http import AsyncResponseStream, Reply, ResponseStream, XrpcResponse

if t.TYPE_CHECKING:
    from atproto_server._base import ServerBase

# fields of a model may have any name, and a coroutine has `close()` too
_PLAIN_TYPES: t.Final = (BaseModel, DotDict, abc.Awaitable, abc.Mapping, bytes, list, str, type(None))
_KNOWN_TYPES_COUNT: t.Final = 1024

_lock = threading.Lock()


@functools.lru_cache(_KNOWN_TYPES_COUNT)
def _is_plain(body_type: t.Type[object]) -> bool:
    return issubclass(body_type, _PLAIN_TYPES)


def _is_closable(body: object) -> bool:
    return callable(getattr(body, 'close', None)) or callable(getattr(body, 'aclose', None))


class ProducedBodies:
    """Everything that one request produced and that has to be closed, whatever becomes of it.

    Args:
        server: Server of the request. The asynchronous one needs a running event loop.
    """

    __slots__ = ('_bodies', '_close_late', '_is_finished', '_server')

    def __init__(self, server: 'ServerBase') -> None:
        self._server = server
        self._bodies: t.List[object] = []
        self._close_late: t.Optional[t.Callable[[object], None]] = None
        self._is_finished = False

    def keep(self, result: object) -> None:
        """Remember the body of a result. It is closed at once if the request is already answered."""
        if _is_plain(type(result)):
            return

        body = result.body if isinstance(result, (Reply, XrpcResponse)) else result
        if _is_plain(type(body)) or not _is_closable(body):
            return

        with _lock:
            if not self._is_finished:
                if not any(known is body for known in self._bodies):
                    self._bodies.append(body)
                return

        if self._close_late is not None:
            self._close_late(body)

    def keep_result(self, function: t.Callable[..., t.Any], *, is_async: bool) -> t.Callable[..., t.Any]:
        """Wrap a function if it runs in a thread, which goes on when nobody waits for its result any more."""
        if is_async or not self._server.is_async:
            return function

        self._close_late = self._server.create_late_closer()

        def call(*arguments: t.Any) -> t.Any:
            result = function(*arguments)
            self.keep(result)
            return result

        return call

    def replace(self, body: object, stream: t.Union[ResponseStream, AsyncResponseStream]) -> None:
        """Remember a stream instead of a body, which it reads and closes."""
        with _lock:
            self._bodies = [known for known in self._bodies if known is not body]
            self._bodies.append(stream)

    def settle(self, response: XrpcResponse, messages: object = None) -> t.Sequence[object]:
        """Finish with a response. A new body may read an old one, so the old one stays open until the new one ends.

        Args:
            response: Final response.
            messages: Messages of an accepted subscription.

        Returns:
            :obj:`list`: What has to be closed now.
        """
        if self._is_all(response.body):
            return ()
        if isinstance(response.body, bytes):
            return self.finish(messages)

        body = response.body
        # an adapter would start another iteration of the body
        response.body = stream = response.aiter_body() if self._server.is_async else response.iter_body()
        unsent = self.finish(body)
        if unsent:
            stream.on_close(functools.partial(self._server.close_bodies, unsent))

        return ()

    def finish(self, used: object = None) -> t.Sequence[object]:
        """Finish, and get what has to be closed: everything except the body that is used."""
        if self._is_all(used):
            return ()

        with _lock:
            self._is_finished = True
            # what was made last may read what was made first
            unsent = [body for body in reversed(self._bodies) if body is not used]
            self._bodies = []
            return unsent

    def _is_all(self, used: object) -> bool:
        """Tell whether nothing else was made and no thread can make more."""
        if self._close_late is not None:
            return False
        if not self._bodies:
            return True

        return len(self._bodies) == 1 and self._bodies[0] is used
