"""Installation of lexicons into a directory of a project, as ``lexicons.json`` describes it."""

import os
import shutil
import typing as t
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import typing_extensions as te

from atproto_lexicon import models
from atproto_lexicon._manifest import (
    FILE_URI_PREFIX,
    LexiconManifest,
    LexiconManifestError,
    Resolution,
    matches_any,
    read_manifest,
    replacing,
    write_json,
    write_manifest,
)
from atproto_lexicon._sources import FoundLexicon, LexiconSources, get_lexicon_path, read_lexicon
from atproto_lexicon.refs import _collect_with_references, get_referenced_nsids

_MAX_THREADS: t.Final = 8

LexiconState: te.TypeAlias = te.Literal['installed', 'missing', 'changed', 'not locked', 'not in the manifest']


@dataclass(frozen=True)
class LexiconStatus:
    nsid: str
    state: LexiconState


class LexiconInstaller:
    """Installs the lexicons of a manifest and everything that they refer to.

    Args:
        manifest_path: Path of ``lexicons.json``. The file may not exist yet.
        lexicon_dir: Directory to install to.

    Raises:
        :class:`LexiconManifestError`: The file is not a manifest.
    """

    def __init__(self, manifest_path: Path, lexicon_dir: Path) -> None:
        self._manifest_path = Path(os.path.abspath(manifest_path))
        self._lexicon_dir = Path(os.path.abspath(lexicon_dir))

        saved = read_manifest(self._manifest_path)
        self._saved = saved
        self._manifest = LexiconManifest.create([], [], {}) if saved is None else saved.upgrade()

    def install(self, additions: t.Collection[str] = (), *, locked: bool = False) -> t.List[str]:
        """Install the lexicons of the manifest. Nothing changes on disk if one of them can not be installed.

        Args:
            additions: NSIDs to add to the manifest. They are obtained again if they are there already.
            locked: Fail if the manifest has to change.

        Returns:
            :obj:`list` of :obj:`str`: NSIDs of all installed lexicons.

        Raises:
            :class:`LexiconManifestError`: The manifest has to change, or a file of another origin is in the way.
            :class:`LexiconResolutionError`: A lexicon can not be obtained.
        """
        return self._install({*self._manifest.lexicons, *additions}, lambda nsid: nsid in additions, locked=locked)

    def update(self, include: t.Collection[str] = ('*',), exclude: t.Collection[str] = ()) -> t.List[str]:
        """Install the latest versions of lexicons, and the locked versions of the others.

        Args:
            include: NSID patterns of the lexicons to update, whether the manifest lists them or others refer to them.
            exclude: NSID patterns of the lexicons to leave as they are.

        Returns:
            :obj:`list` of :obj:`str`: NSIDs of all installed lexicons.

        Raises:
            :class:`LexiconManifestError`: A file of another origin is in the way.
            :class:`LexiconResolutionError`: A lexicon can not be obtained.
        """
        return self._install(
            set(self._manifest.lexicons),
            lambda nsid: matches_any(include, nsid) and not matches_any(exclude, nsid),
            locked=False,
        )

    def _install(self, roots: t.Set[str], is_outdated: t.Callable[[str], bool], *, locked: bool) -> t.List[str]:
        lexicons = self._collect(roots, is_outdated)
        resolutions = {nsid: Resolution(uri=lexicon.uri, cid=lexicon.cid) for nsid, lexicon in lexicons.items()}
        manifest = LexiconManifest.create(self._manifest.resolvers or [], roots, resolutions)

        if locked:
            self._ensure_unchanged(manifest)

        for nsid, lexicon in lexicons.items():
            self._ensure_replaceable(nsid, lexicon)

        for nsid, lexicon in lexicons.items():
            self._place(get_lexicon_path(self._lexicon_dir, nsid), lexicon)

        for nsid in self._manifest.resolutions.keys() - resolutions.keys():
            self._remove(nsid)

        if not locked:
            write_manifest(self._manifest_path, manifest)

        self._manifest = manifest
        return sorted(lexicons)

    def get_status(self) -> t.List[LexiconStatus]:
        """Compare the directory with the manifest, without the network."""
        resolutions = self._manifest.resolutions
        states: t.Dict[str, LexiconState] = {
            nsid: self._get_state(nsid, resolution) for nsid, resolution in resolutions.items()
        }
        for nsid in self._manifest.lexicons:
            states.setdefault(nsid, 'not locked')
        for path in self._lexicon_dir.rglob('*.json'):
            nsid = '.'.join(path.relative_to(self._lexicon_dir).with_suffix('').parts)
            states.setdefault(nsid, 'not in the manifest')

        return [LexiconStatus(nsid, state) for nsid, state in sorted(states.items())]

    def _collect(self, roots: t.Set[str], is_outdated: t.Callable[[str], bool]) -> t.Dict[str, FoundLexicon]:
        sources = LexiconSources(self._manifest.resolvers or [], self._manifest_path.parent)

        def find(nsid: str) -> FoundLexicon:
            installed = None if is_outdated(nsid) else self._find_installed(nsid)
            return installed or sources.find(nsid)

        try:
            with ThreadPoolExecutor(_MAX_THREADS) as executor:
                return _collect_with_references(
                    roots, lambda nsids: executor.map(find, nsids), lambda lexicon: _get_dependencies(lexicon.parsed)
                )
        finally:
            sources.close()

    def _find_installed(self, nsid: str) -> t.Optional[FoundLexicon]:
        """Get a locked lexicon without the network, if its file exists and is the locked version."""
        resolution = self._manifest.resolutions.get(nsid)
        if resolution is None:
            return None

        if resolution.uri.startswith(FILE_URI_PREFIX):
            return read_lexicon(self._resolve_file_uri(resolution.uri), nsid, resolution.uri)

        if self._get_state(nsid, resolution) != 'installed':
            return None

        return read_lexicon(get_lexicon_path(self._lexicon_dir, nsid), nsid, resolution.uri)

    def _ensure_unchanged(self, manifest: LexiconManifest) -> None:
        if self._saved is None:
            raise LexiconManifestError(f'{self._manifest_path} does not exist')
        if self._saved.version != manifest.version:
            raise LexiconManifestError(f'{self._manifest_path} has the old version {self._saved.version}')

        old, new = self._manifest.resolutions, manifest.resolutions
        changed = sorted(nsid for nsid in old.keys() | new.keys() if old.get(nsid) != new.get(nsid))
        if changed:
            raise LexiconManifestError(f'{self._manifest_path} is out of date: {", ".join(changed)}')

    def _ensure_replaceable(self, nsid: str, lexicon: FoundLexicon) -> None:
        """Check that the place of a lexicon has no file that only the user can restore."""
        path = get_lexicon_path(self._lexicon_dir, nsid)
        if path == lexicon.path or path.is_symlink():
            return

        resolution = self._manifest.resolutions.get(nsid)
        if resolution is not None and not self._is_origin(path, resolution):
            return

        existing = read_lexicon(path, nsid, lexicon.uri)
        if existing is not None and existing.cid != lexicon.cid:
            raise LexiconManifestError(f'{path} is not from the manifest. Move the file to install the lexicon')

    def _place(self, path: Path, lexicon: FoundLexicon) -> None:
        if lexicon.path == path:
            return

        if lexicon.path is None:
            write_json(path, lexicon.document)
            return

        with replacing(path) as temporary:
            try:
                temporary.symlink_to(os.path.relpath(lexicon.path, path.parent))
            except OSError:
                # Windows lets only some users create links
                shutil.copyfile(lexicon.path, temporary)

    def _remove(self, nsid: str) -> None:
        """Remove a lexicon that is not needed any more, unless its file has changes of its own."""
        path = get_lexicon_path(self._lexicon_dir, nsid)
        resolution = self._manifest.resolutions[nsid]
        if self._is_origin(path, resolution):
            return

        if path.is_symlink() or self._get_state(nsid, resolution) == 'installed':
            path.unlink()

    def _get_state(self, nsid: str, resolution: Resolution) -> LexiconState:
        try:
            installed = read_lexicon(get_lexicon_path(self._lexicon_dir, nsid), nsid, resolution.uri)
        except LexiconManifestError:
            return 'changed'

        if installed is None:
            return 'missing'

        return 'installed' if installed.cid == resolution.cid else 'changed'

    def _is_origin(self, path: Path, resolution: Resolution) -> bool:
        """Tell whether a file is where a lexicon comes from, and not a copy."""
        return resolution.uri.startswith(FILE_URI_PREFIX) and self._resolve_file_uri(resolution.uri) == path

    def _resolve_file_uri(self, uri: str) -> Path:
        return Path(os.path.normpath(self._manifest_path.parent / uri[len(FILE_URI_PREFIX) :]))


def _get_dependencies(document: models.LexiconDoc) -> t.Set[str]:
    dependencies = get_referenced_nsids(document)
    for definition in document.defs.values():
        if isinstance(definition, models.LexSpace):
            dependencies.update(definition.collections)

    return dependencies - {document.id}
