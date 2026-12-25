import typing as t

import typing_extensions as te

if t.TYPE_CHECKING:
    import httpx


class NetworkPolicy(t.NamedTuple):
    """What a client may connect to."""

    allow_http: bool
    allow_private_network: bool


@te.runtime_checkable
class AuthSession(te.Protocol):
    """Session that authenticates the requests of a client by itself.

    OAuth sessions of :py:mod:`atproto_oauth` implement it.

    A client with such a session requests only HTTPS URLs of public hosts. A session changes that with the optional
    attributes ``allow_http``, for ``http`` URLs and loopback hosts, and ``allow_private_network``.
    """

    @property
    def did(self) -> str:
        """DID of the account."""
        ...

    @property
    def pds_endpoint(self) -> str:
        """URL of the account's PDS."""
        ...

    @property
    def httpx_auth(self) -> 'httpx.Auth':
        """Authentication to send the requests with."""
        ...
