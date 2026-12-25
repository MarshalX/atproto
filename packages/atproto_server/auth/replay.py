"""Memory of used tokens."""

import abc
import heapq
import threading
import time
import typing as t

import typing_extensions as te

_DEFAULT_MAX_ENTRIES: t.Final = 100_000


class ReplayStore(abc.ABC):
    """Remembers the tokens that were used. Processes that serve one audience should share it."""

    @abc.abstractmethod
    def add(self, key: str, expires_at: float) -> bool:
        """Remember a token. Checking and storing must be one atomic step.

        Args:
            key: Key of the token, of a fixed length.
            expires_at: Unix time in seconds after which the token is not accepted, so the key can be dropped.

        Returns:
            :obj:`bool`: ``True`` if the key is new, ``False`` if the token was used before.
        """


class AsyncReplayStore(abc.ABC):
    """Remembers the tokens that were used. Processes that serve one audience should share it."""

    @abc.abstractmethod
    async def add(self, key: str, expires_at: float) -> bool:
        """Remember a token. Checking and storing must be one atomic step.

        Args:
            key: Key of the token, of a fixed length.
            expires_at: Unix time in seconds after which the token is not accepted, so the key can be dropped.

        Returns:
            :obj:`bool`: ``True`` if the key is new, ``False`` if the token was used before.
        """


class MemoryReplayStore(ReplayStore):
    """Replay store of one process. Thread-safe.

    Args:
        max_entries: Number of tokens to remember. When there are more, those that expire first are forgotten.

    Raises:
        :class:`ValueError`: ``max_entries`` is less than 1.
    """

    def __init__(self, max_entries: int = _DEFAULT_MAX_ENTRIES) -> None:
        if max_entries < 1:
            raise ValueError('max_entries must be at least 1')

        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._keys: t.Set[str] = set()
        self._expirations: t.List[t.Tuple[float, str]] = []

    def __len__(self) -> int:
        return len(self._keys)

    @te.override
    def add(self, key: str, expires_at: float) -> bool:
        with self._lock:
            now = time.time()
            while self._expirations and self._expirations[0][0] < now:
                self._forget_first()

            if key in self._keys:
                return False

            if len(self._keys) >= self._max_entries:
                self._forget_first()

            self._keys.add(key)
            heapq.heappush(self._expirations, (expires_at, key))
            return True

    def _forget_first(self) -> None:
        _, key = heapq.heappop(self._expirations)
        self._keys.remove(key)


class AsyncMemoryReplayStore(AsyncReplayStore):
    """Replay store of one process. Thread-safe.

    Args:
        max_entries: Number of tokens to remember. When there are more, those that expire first are forgotten.

    Raises:
        :class:`ValueError`: ``max_entries`` is less than 1.
    """

    def __init__(self, max_entries: int = _DEFAULT_MAX_ENTRIES) -> None:
        self._store = MemoryReplayStore(max_entries)

    def __len__(self) -> int:
        return len(self._store)

    @te.override
    async def add(self, key: str, expires_at: float) -> bool:
        return self._store.add(key, expires_at)
