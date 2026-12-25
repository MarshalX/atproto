"""Storage of lexicons that were obtained from the network."""

import abc
import json
import os
import threading
import typing as t
from collections import OrderedDict
from dataclasses import dataclass

import typing_extensions as te
from atproto_core._sqlite import Database

_SCHEMA_VERSION: t.Final = 1
_SCHEMA: t.Final = (
    (
        'CREATE TABLE lexicon (nsid TEXT PRIMARY KEY, uri TEXT NOT NULL, cid TEXT NOT NULL, '
        'document TEXT NOT NULL, fetched_at REAL NOT NULL)'
    ),
)
# measured: the tuple, the string headers, the number and the place in the dictionary
_ENTRY_OVERHEAD: t.Final = 400


@dataclass(frozen=True)
class ResolvedLexicon:
    """Lexicon document with its origin.

    Attributes:
        nsid: NSID of the lexicon.
        uri: AT URI of the record that holds the document.
        cid: CID of that record.
        document: The document as JSON data.
        fetched_at: Unix time in seconds.
    """

    nsid: str
    uri: str
    cid: str
    document: t.Dict[str, t.Any]
    fetched_at: float


class LexiconStore(abc.ABC):
    """Keeps resolved lexicons. Processes may share one. Must be thread-safe."""

    @abc.abstractmethod
    def get(self, nsid: str) -> t.Optional[ResolvedLexicon]:
        """Get a lexicon, however old it is."""

    @abc.abstractmethod
    def set(self, lexicon: ResolvedLexicon) -> None:
        """Add a lexicon or replace the one with the same NSID."""


class AsyncLexiconStore(abc.ABC):
    """Keeps resolved lexicons. Processes may share one."""

    @abc.abstractmethod
    async def get(self, nsid: str) -> t.Optional[ResolvedLexicon]:
        """Get a lexicon, however old it is."""

    @abc.abstractmethod
    async def set(self, lexicon: ResolvedLexicon) -> None:
        """Add a lexicon or replace the one with the same NSID."""


class MemoryLexiconStore(LexiconStore):
    """Lexicon store of one process.

    Args:
        max_size: About how many bytes of memory to use. The least recently used lexicons are dropped first.
            By default all are kept: then limit the NSIDs with ``allow`` of the catalog.
    """

    def __init__(self, *, max_size: t.Optional[int] = None) -> None:
        self._max_size = max_size
        self._size = 0
        self._lock = threading.Lock()
        # parsed documents would take many times as much memory
        self._lexicons: OrderedDict[str, t.Tuple[str, str, str, float]] = OrderedDict()

    @te.override
    def get(self, nsid: str) -> t.Optional[ResolvedLexicon]:
        with self._lock:
            entry = self._lexicons.get(nsid)
            if entry is None:
                return None

            self._lexicons.move_to_end(nsid)

        uri, cid, document, fetched_at = entry
        return ResolvedLexicon(nsid, uri, cid, json.loads(document), fetched_at)

    @te.override
    def set(self, lexicon: ResolvedLexicon) -> None:
        document = json.dumps(lexicon.document)
        with self._lock:
            if lexicon.nsid in self._lexicons:
                self._remove(lexicon.nsid)

            self._lexicons[lexicon.nsid] = (lexicon.uri, lexicon.cid, document, lexicon.fetched_at)
            self._size += _get_entry_size(lexicon.nsid, lexicon.uri, lexicon.cid, document)
            while self._max_size is not None and self._size > self._max_size:
                self._remove(next(iter(self._lexicons)))

    def _remove(self, nsid: str) -> None:
        uri, cid, document, _ = self._lexicons.pop(nsid)
        self._size -= _get_entry_size(nsid, uri, cid, document)


def _get_entry_size(nsid: str, uri: str, cid: str, document: str) -> int:
    return _ENTRY_OVERHEAD + len(nsid) + len(uri) + len(cid) + len(document)


class SQLiteLexiconStore(LexiconStore):
    """Lexicon store in one SQLite file, which survives restarts. Threads and processes of one machine can share it.

    Warning:
        The file must be on a local disk and used for nothing else.

    Args:
        path: Path of the file. Created on first use.

    Raises:
        :class:`ValueError`: ``path`` names an in-memory database.
    """

    def __init__(self, path: t.Union[str, 'os.PathLike[str]']) -> None:
        if os.fspath(path) in {'', ':memory:'}:
            raise ValueError('The path must name a file. Use MemoryLexiconStore to keep lexicons in memory')

        self._database = Database(path, _SCHEMA, _SCHEMA_VERSION, synchronous='NORMAL')

    @te.override
    def get(self, nsid: str) -> t.Optional[ResolvedLexicon]:
        with self._database.connect() as connection:
            row = connection.execute(
                'SELECT uri, cid, document, fetched_at FROM lexicon WHERE nsid = ?', (nsid,)
            ).fetchone()

        if row is None:
            return None

        uri, cid, document, fetched_at = row
        return ResolvedLexicon(nsid, uri, cid, json.loads(document), fetched_at)

    @te.override
    def set(self, lexicon: ResolvedLexicon) -> None:
        row = (lexicon.nsid, lexicon.uri, lexicon.cid, json.dumps(lexicon.document), lexicon.fetched_at)
        with self._database.write() as connection:
            connection.execute('INSERT OR REPLACE INTO lexicon VALUES (?, ?, ?, ?, ?)', row)

    def close(self) -> None:
        """Close the file. It is opened again when it is used."""
        self._database.close()
