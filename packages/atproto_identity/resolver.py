import typing as t

from atproto_identity.did.resolver import AsyncDidResolver, DidResolver
from atproto_identity.handle.resolver import AsyncHandleResolver, HandleResolver

if t.TYPE_CHECKING:
    from atproto_identity.cache.base_cache import AsyncDidBaseCache, DidBaseCache


class IdResolver:
    """Identity Resolver.

    This resolver is used to resolve identities.
    DID and Handle identifies are supported.

    Note:
        Default PLC directory URL is https://plc.directory.
        Default request timeout is 3 seconds.

    Args:
        plc_url: PLC directory URL.
        timeout: Request timeout.
        cache: DID cache.
        allow_localhost: Resolve ``did:web:localhost``, with or without a port, over HTTP. For development.
        allow_private_network: Also request handles and ``did:web`` hosts of a private network.
    """

    def __init__(
        self,
        plc_url: t.Optional[str] = None,
        timeout: t.Optional[float] = None,
        cache: t.Optional['DidBaseCache'] = None,
        backup_nameservers: t.Optional[t.List[str]] = None,
        *,
        allow_localhost: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        self._handle = HandleResolver(timeout, backup_nameservers, allow_private_network=allow_private_network)
        self._did = DidResolver(
            plc_url, timeout, cache, allow_localhost=allow_localhost, allow_private_network=allow_private_network
        )

    @property
    def handle(self) -> HandleResolver:
        """Handle Resolver.

        This resolver is used to resolve handles.
        """
        return self._handle

    @property
    def did(self) -> DidResolver:
        """DID Resolver.

        This resolver is used to resolve DIDs.
        PLC and Web DID methods are supported.
        """
        return self._did


class AsyncIdResolver:
    """Asynchronous Identity Resolver.

    This resolver is used to resolve identities.
    DID and Handle identifies are supported.

    Note:
        Default PLC directory URL is https://plc.directory.
        Default request timeout is 3 seconds.

    Args:
        plc_url: PLC directory URL.
        timeout: Request timeout.
        cache: DID cache.
        allow_localhost: Resolve ``did:web:localhost``, with or without a port, over HTTP. For development.
        allow_private_network: Also request handles and ``did:web`` hosts of a private network.
    """

    def __init__(
        self,
        plc_url: t.Optional[str] = None,
        timeout: t.Optional[float] = None,
        cache: t.Optional['AsyncDidBaseCache'] = None,
        backup_nameservers: t.Optional[t.List[str]] = None,
        *,
        allow_localhost: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        self._handle = AsyncHandleResolver(timeout, backup_nameservers, allow_private_network=allow_private_network)
        self._did = AsyncDidResolver(
            plc_url, timeout, cache, allow_localhost=allow_localhost, allow_private_network=allow_private_network
        )

    @property
    def handle(self) -> AsyncHandleResolver:
        """Handle Resolver.

        This resolver is used to resolve handles.
        """
        return self._handle

    @property
    def did(self) -> AsyncDidResolver:
        """DID Resolver.

        This resolver is used to resolve DIDs.
        PLC and Web DID methods are supported.
        """
        return self._did
