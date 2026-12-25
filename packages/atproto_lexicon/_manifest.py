"""The ``lexicons.json`` file: which lexicons a project uses, where they come from, and their locked versions."""

import contextlib
import json
import os
import re
import secrets
import typing as t
from pathlib import Path

import typing_extensions as te
from atproto_core.exceptions import AtProtocolError
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError

from atproto_lexicon.parser import _describe_error
from atproto_lexicon.string_formats import validate_at_identifier, validate_at_uri, validate_cid, validate_nsid

FILE_URI_PREFIX: t.Final = 'file://'
HTTP_URL_PREFIXES: t.Final = ('https://', 'http://')

_VERSION: t.Final = 2
_RELATIVE_PATH_PREFIXES: t.Final = ('./', '../')


class LexiconManifestError(AtProtocolError):
    """The manifest of installed lexicons, or a file that it describes, is not as expected."""


def _checked_by(validate: t.Callable[[str], None]) -> AfterValidator:
    def check(value: str) -> str:
        validate(value)
        return value

    return AfterValidator(check)


def _validate_relative_path(value: str) -> None:
    if not value.startswith(_RELATIVE_PATH_PREFIXES):
        raise ValueError("Expected a path that starts with './' or '../'")


def _validate_https_url(value: str) -> None:
    if not value.startswith('https://'):
        raise ValueError('Expected an HTTPS URL')


def _validate_resolution_uri(value: str) -> None:
    if value.startswith(FILE_URI_PREFIX):
        _validate_relative_path(value[len(FILE_URI_PREFIX) :])
    elif not value.startswith(HTTP_URL_PREFIXES):
        validate_at_uri(value)


_Nsid = te.Annotated[str, _checked_by(validate_nsid)]


def matches_any(patterns: t.Iterable[str], nsid: str) -> bool:
    return any(re.fullmatch(re.escape(pattern).replace(r'\*', '.+'), nsid) for pattern in patterns)


class DirectoryResolverConfig(BaseModel):
    model_config = ConfigDict(extra='allow')

    type: te.Literal['directory']
    path: te.Annotated[str, _checked_by(_validate_relative_path)]
    include: t.Optional[t.List[str]] = None
    exclude: t.Optional[t.List[str]] = None


class RepoResolverConfig(BaseModel):
    model_config = ConfigDict(extra='allow')

    type: te.Literal['repo']
    repo: te.Annotated[str, _checked_by(validate_at_identifier)]
    include: t.Optional[t.List[str]] = None
    exclude: t.Optional[t.List[str]] = None


class HttpResolverConfig(BaseModel):
    model_config = ConfigDict(extra='allow')

    type: te.Literal['http']
    base: te.Annotated[str, _checked_by(_validate_https_url)]
    include: t.Optional[t.List[str]] = None
    exclude: t.Optional[t.List[str]] = None


ResolverConfig: te.TypeAlias = t.Union[DirectoryResolverConfig, RepoResolverConfig, HttpResolverConfig]


def is_responsible(resolver: ResolverConfig, nsid: str) -> bool:
    is_included = resolver.include is None or matches_any(resolver.include, nsid)
    return is_included and not matches_any(resolver.exclude or (), nsid)


def must_have(resolver: ResolverConfig) -> bool:
    """Tell whether a lexicon that a resolver is responsible for must not come from elsewhere."""
    return resolver.include is not None and resolver.exclude is None


class Resolution(BaseModel):
    uri: te.Annotated[str, _checked_by(_validate_resolution_uri)]
    cid: te.Annotated[str, _checked_by(validate_cid)]


class LexiconManifest(BaseModel):
    version: te.Literal[1, 2]
    resolvers: t.Optional[t.List[te.Annotated[ResolverConfig, Field(discriminator='type')]]] = None
    lexicons: t.List[_Nsid]
    resolutions: t.Dict[_Nsid, Resolution]

    @classmethod
    def create(
        cls,
        resolvers: t.Sequence[ResolverConfig],
        lexicons: t.Iterable[str],
        resolutions: t.Mapping[str, Resolution],
    ) -> te.Self:
        """Create a manifest of the current version, in the order in which it is written."""
        return cls(
            version=_VERSION,
            resolvers=[resolver for resolver in resolvers if resolver.include != []] or None,
            lexicons=sorted(set(lexicons)),
            resolutions=dict(sorted(resolutions.items())),
        )

    def upgrade(self) -> 'LexiconManifest':
        """Get the same manifest in the form in which it is written."""
        # version 1 has no resolvers
        resolvers = (self.resolvers or []) if self.version == _VERSION else []
        return self.create(resolvers, self.lexicons, self.resolutions)


def read_manifest(path: Path) -> t.Optional[LexiconManifest]:
    """Read a manifest, or return :obj:`None` if there is no file.

    Raises:
        :class:`LexiconManifestError`: The file is not a manifest.
    """
    try:
        return LexiconManifest.model_validate(json.loads(path.read_text(encoding='UTF-8')))
    except FileNotFoundError:
        return None
    except (ValidationError, ValueError, RecursionError) as e:
        raise LexiconManifestError(f'Can not read {path}: {_describe_error(e)}') from e


def write_manifest(path: Path, manifest: LexiconManifest) -> None:
    # Path.resolve() keeps a link to a missing file on Windows before Python 3.10
    write_json(Path(os.path.realpath(path)), manifest.model_dump(exclude_none=True))


def write_json(path: Path, data: object) -> None:
    with replacing(path) as temporary:
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='UTF-8')


@contextlib.contextmanager
def replacing(path: Path) -> t.Generator[Path, None, None]:
    """Get a free path to create a file at. The file then takes the place of another one in a single step."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'.{secrets.token_hex(16)}.tmp')
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
