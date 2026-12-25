"""Places that lexicons are installed from."""

import json
import os
import threading
import typing as t
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import dns.resolver
from atproto_core._effects import Flow, call, run_flow
from atproto_core._safe_http import HttpClient, HttpResponse
from atproto_core.exceptions import AtProtocolError
from atproto_core.nsid import NSID
from atproto_core.uri.space import is_did
from atproto_identity.cache.in_memory_cache import DidInMemoryCache
from atproto_identity.resolver import IdResolver
from atproto_repo._blocks import block_cid

from atproto_lexicon import models
from atproto_lexicon._manifest import (
    FILE_URI_PREFIX,
    DirectoryResolverConfig,
    HttpResolverConfig,
    LexiconManifestError,
    RepoResolverConfig,
    ResolverConfig,
    is_responsible,
    must_have,
)
from atproto_lexicon._messages import shorten
from atproto_lexicon._resolution import LexiconResolver, ensure_success, parse_json, retry_flow
from atproto_lexicon.exceptions import LexiconParsingError, LexiconResolutionError


@dataclass(frozen=True)
class FoundLexicon:
    """A lexicon and its origin.

    Attributes:
        uri: Origin as the manifest records it.
        document: The document as JSON data.
        parsed: The same document, parsed.
        path: The file, if the origin is a file.
    """

    uri: str
    document: t.Dict[str, t.Any]
    parsed: models.LexiconDoc
    path: t.Optional[Path] = None

    @property
    def cid(self) -> str:
        return str(block_cid(self.document))


def get_lexicon_path(directory: Path, nsid: str) -> Path:
    """Get the place of a lexicon in a directory: ``com/example/note.json`` for ``com.example.note``."""
    *parents, name = NSID.from_str(nsid).segments
    return directory.joinpath(*parents, f'{name}.json')


def read_lexicon(path: Path, nsid: str, uri: str) -> t.Optional[FoundLexicon]:
    """Read a lexicon from a file, or return :obj:`None` if there is no file.

    Raises:
        :class:`LexiconManifestError`: The file is not the lexicon with the given NSID.
    """
    try:
        document = json.loads(path.read_text(encoding='UTF-8'))
        return FoundLexicon(uri, document, parse_json(nsid, document), path)
    except FileNotFoundError:
        return None
    except (LexiconParsingError, ValueError, RecursionError) as e:
        raise LexiconManifestError(f'Can not read {path}: {e}') from e


def to_file_uri(path: Path, base_directory: Path) -> str:
    relative = Path(os.path.relpath(path, base_directory)).as_posix()
    return f'{FILE_URI_PREFIX}{relative}' if relative.startswith('../') else f'{FILE_URI_PREFIX}./{relative}'


class LexiconSources:
    """Finds lexicons with the resolvers of a manifest in their order, and then with the network. Thread-safe.

    Args:
        configs: Resolvers of the manifest.
        base_directory: Directory of the manifest, which paths are relative to.
    """

    def __init__(self, configs: t.Sequence[ResolverConfig], base_directory: Path) -> None:
        self._configs = configs
        self._base_directory = base_directory
        self._http = HttpClient()
        self._id_resolver = IdResolver(cache=DidInMemoryCache())
        self._resolver = LexiconResolver(self._id_resolver, self._http, dns.resolver)

        self._lock = threading.Lock()
        self._dids: t.Dict[str, str] = {}

    def find(self, nsid: str) -> FoundLexicon:
        """Find a lexicon.

        Raises:
            :class:`LexiconManifestError`: A file is not valid, or the directory of a resolver does not exist.
            :class:`LexiconResolutionError`: The lexicon can not be obtained.
        """
        for config in self._configs:
            if not is_responsible(config, nsid):
                continue

            lexicon = self._ask(config, nsid)
            if lexicon is not None:
                return lexicon
            if must_have(config):
                raise LexiconResolutionError(
                    shorten(f'The {config.type} resolver includes {nsid} but does not have it')
                )

        resolved = run_flow(self._resolver.resolve_flow(nsid))
        return FoundLexicon(resolved.uri, resolved.document, parse_json(nsid, resolved.document))

    def close(self) -> None:
        self._http.close()

    def _ask(self, config: ResolverConfig, nsid: str) -> t.Optional[FoundLexicon]:
        if isinstance(config, DirectoryResolverConfig):
            return self._find_in_directory(config, nsid)
        if isinstance(config, RepoResolverConfig):
            return self._find_in_repo(config, nsid)

        return run_flow(self._find_at_url_flow(config, nsid))

    def _find_in_directory(self, config: DirectoryResolverConfig, nsid: str) -> t.Optional[FoundLexicon]:
        directory = Path(os.path.normpath(self._base_directory / config.path))
        if not directory.is_dir():
            raise LexiconManifestError(f'{directory} of a directory resolver does not exist')

        path = get_lexicon_path(directory, nsid)
        return read_lexicon(path, nsid, to_file_uri(path, self._base_directory))

    def _find_in_repo(self, config: RepoResolverConfig, nsid: str) -> t.Optional[FoundLexicon]:
        resolved = run_flow(self._resolver.fetch_flow(self._get_did(config.repo), nsid))
        if resolved is None:
            return None

        return FoundLexicon(resolved.uri, resolved.document, parse_json(nsid, resolved.document))

    def _get_did(self, repo: str) -> str:
        if is_did(repo):
            return repo

        with self._lock:
            if repo not in self._dids:
                self._dids[repo] = self._id_resolver.handle.ensure_resolve(repo)

            return self._dids[repo]

    def _find_at_url_flow(self, config: HttpResolverConfig, nsid: str) -> Flow[t.Optional[FoundLexicon]]:
        url = urljoin(f'{config.base.rstrip("/")}/', f'{nsid.replace(".", "/")}.json')
        try:
            response = yield from retry_flow(lambda: self._get_flow(url))
            if response is None:
                return None

            document = response.json()
            return FoundLexicon(url, document, parse_json(nsid, document))
        except AtProtocolError as e:
            raise LexiconResolutionError(shorten(f'Can not get lexicon {nsid} from {url}: {e}')) from e

    def _get_flow(self, url: str) -> Flow[t.Optional[HttpResponse]]:
        response: HttpResponse = yield call(self._http.request, 'GET', url)
        if response.status_code == 404:
            return None

        ensure_success(response, url)
        return response
