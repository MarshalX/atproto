import json
import os
import tempfile
import threading
import typing as t


class JsonFileStore:
    """Storage in one JSON file. For command line tools and scripts used by a single account holder.

    Values are written as returned by their ``to_dict()`` and read back as dictionaries,
    which the OAuth clients accept.

    Warning:
        Sessions hold tokens and private keys. On POSIX systems the file is created readable by its owner only;
        on Windows it gets the permissions of its directory. Keep it out of version control.
        Concurrent processes are not coordinated.

    Args:
        path: Path of the file. Created on the first write.
    """

    def __init__(self, path: t.Union[str, 'os.PathLike[str]']) -> None:
        self._path = os.fspath(path)
        self._lock = threading.Lock()

    def _read(self) -> t.Dict[str, t.Any]:
        try:
            with open(self._path, encoding='UTF-8') as f:
                content: t.Any = json.load(f)
        except FileNotFoundError:
            return {}

        if not isinstance(content, dict):
            raise ValueError(f'{self._path!r} is not a JSON object')  # noqa: TRY004

        return t.cast('t.Dict[str, t.Any]', content)

    def _write(self, content: t.Dict[str, t.Any]) -> None:
        directory = os.path.dirname(os.path.abspath(self._path))
        # mkstemp creates the file with owner-only permissions where the system has them
        descriptor, temporary_path = tempfile.mkstemp(dir=directory, prefix='.oauth-', suffix='.tmp')
        try:
            with os.fdopen(descriptor, 'w', encoding='UTF-8') as f:
                json.dump(content, f)

            os.replace(temporary_path, self._path)
        except BaseException:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)

            raise

    def get(self, key: str) -> t.Optional[t.Dict[str, t.Any]]:
        """Return the value of the key, or :obj:`None` when there is none."""
        with self._lock:
            value = self._read().get(key)

        return value if isinstance(value, dict) else None

    def set(self, key: str, value: t.Any) -> None:
        """Store the value in place of the previous one of the key."""
        data = value.to_dict() if hasattr(value, 'to_dict') else value
        with self._lock:
            content = self._read()
            content[key] = data
            self._write(content)

    def delete(self, key: str) -> None:
        """Delete the key, if there is one."""
        with self._lock:
            content = self._read()
            if key in content:
                del content[key]
                self._write(content)
