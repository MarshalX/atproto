"""Projects that ``atp new`` creates."""

import typing as t
from pathlib import Path

_TEMPLATES: t.Final = Path(__file__).parent / 'templates'
_SUFFIX: t.Final = '.tmpl'


def copy_template(name: str, directory: Path) -> t.List[Path]:
    """Write the files of a template.

    Args:
        name: Name of the template.
        directory: Where to write. Created if missing.

    Returns:
        :obj:`list` of :obj:`pathlib.Path`: Written files, relative to the directory.

    Raises:
        :class:`FileExistsError`: The directory is not empty.
    """
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise FileExistsError(f'{directory} already exists and is not empty')

    template = _TEMPLATES / name
    written = []
    for source in sorted(template.rglob(f'*{_SUFFIX}')):
        path = source.relative_to(template).with_suffix('')
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        written.append(path)

    return written
