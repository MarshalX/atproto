import typing as t

import httpx

#: Everything that httpx raises for a hostile URL, redirect or response. Its IDNA errors are ValueError.
REQUEST_ERRORS: t.Final = (httpx.HTTPError, httpx.InvalidURL, ValueError)

# 410 is a tombstone: the owner has deactivated the DID
NOT_FOUND_STATUS_CODES: t.Final = frozenset({404, 410})

#: Seconds to wait for a host that somebody else chose.
DEFAULT_TIMEOUT: t.Final = 3.0
