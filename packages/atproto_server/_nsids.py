"""Sets of methods given as patterns."""

import typing as t

from atproto_core.nsid import validate_nsid

_ANY: t.Final = '*'
_ANY_SUFFIX: t.Final = '.*'


class NsidPatterns:
    """Set of methods. The comparison ignores case, so that no spelling of a name escapes it.

    Args:
        patterns: NSIDs, namespaces such as ``app.bsky.feed.*``, or ``*`` for everything.

    Raises:
        :class:`ValueError`: There are no patterns, or one is malformed.
    """

    def __init__(self, patterns: t.Collection[str]) -> None:
        if isinstance(patterns, str) or not patterns:
            raise ValueError('Methods must be a list of NSIDs or of namespaces such as "app.bsky.feed.*"')
        for pattern in patterns:
            _check_pattern(pattern)

        names = {pattern.lower() for pattern in patterns}
        self._has_all = _ANY in names
        self._prefixes = tuple(name[:-1] for name in names if name.endswith(_ANY_SUFFIX))
        self._names = frozenset(names)

    def __contains__(self, nsid: str) -> bool:
        name = nsid.lower()
        return self._has_all or name in self._names or name.startswith(self._prefixes)


def _check_pattern(pattern: str) -> None:
    if pattern == _ANY:
        return

    # a namespace may be shorter than an NSID, which has at least three segments
    nsid = f'{pattern[: -len(_ANY_SUFFIX)]}.a.a' if pattern.endswith(_ANY_SUFFIX) else pattern
    if not validate_nsid(nsid, soft_fail=True):
        raise ValueError(f'{pattern!r} is not an NSID or a namespace such as "app.bsky.feed.*"')
