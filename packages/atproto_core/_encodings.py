"""Compression of HTTP responses."""

import typing as t

if t.TYPE_CHECKING:
    import httpx

# httpx passes the data of any other encoding on as it is
_COMPRESSIONS: t.Final = frozenset({'gzip', 'deflate', 'br', 'zstd'})


def get_compressions(headers: 'httpx.Headers') -> t.List[str]:
    """Get the encodings of a response that ``httpx`` decompresses, in the order they were applied."""
    encodings = headers.get_list('content-encoding', split_commas=True)
    names = [encoding.strip().lower() for encoding in encodings]
    return [name for name in names if name in _COMPRESSIONS]
