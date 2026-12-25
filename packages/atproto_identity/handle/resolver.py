import typing as t

import dns.asyncresolver
import dns.resolver
from atproto_core._safe_http import AsyncHttpClient, HttpClient, HttpRequestError, HttpResponse
from atproto_core._syntax import is_handle
from dns.exception import DNSException
from dns.rdtypes.txtbase import TXTBase

from atproto_identity._http import DEFAULT_TIMEOUT
from atproto_identity.exceptions import DidNotFoundError

_ATPROTO_SUBDOMAIN = '_atproto'
_ATPROTO_RECORD_TYPE = 'TXT'
_ATPROTO_TXT_PREFIX = 'did='
_ATPROTO_TXT_PREFIX_LEN = len(_ATPROTO_TXT_PREFIX)
_ATPROTO_WELL_KNOWN_PATH = '/.well-known/atproto-did'
_ATPROTO_DID_PREFIX = 'did:'


class _HandleResolverBase:
    @staticmethod
    def _find_text_record(answers: dns.resolver.Answer) -> t.Optional[str]:
        for answer in answers:
            if not isinstance(answer, TXTBase):
                continue

            for item in answer.strings:
                value = item.decode('UTF-8', errors='replace')
                if value.startswith(_ATPROTO_TXT_PREFIX):
                    return value[_ATPROTO_TXT_PREFIX_LEN:]

        return None

    @staticmethod
    def _get_qname(handle: str) -> str:
        return f'{_ATPROTO_SUBDOMAIN}.{handle}'

    @staticmethod
    def _get_well_known_url(handle: str) -> str:
        return f'https://{handle}{_ATPROTO_WELL_KNOWN_PATH}'

    @staticmethod
    def _get_did_from_response(response: HttpResponse) -> t.Optional[str]:
        if not response.is_success:
            return None

        lines = response.content.decode('UTF-8', errors='replace').splitlines()
        if not lines:
            return None

        first_line = lines[0].strip()
        if first_line.startswith(_ATPROTO_DID_PREFIX):
            return first_line

        return None


class HandleResolver(_HandleResolverBase):
    """Handle Resolver.

    Args:
        timeout: Request timeout.
        backup_nameservers: Backup nameservers (for DNS resolve).
        allow_private_network: Also request handles that are hosts of a private network.
    """

    def __init__(
        self,
        timeout: t.Optional[float] = None,
        backup_nameservers: t.Optional[t.List[str]] = None,
        *,
        allow_private_network: bool = False,
    ) -> None:
        self._timeout = timeout
        self._backup_nameservers = backup_nameservers  # TODO(MarshalX): implement

        self._dns_resolver = dns.resolver
        self._http_client = HttpClient(
            timeout=DEFAULT_TIMEOUT if timeout is None else timeout, allow_private_network=allow_private_network
        )

    def resolve(self, handle: str) -> t.Optional[str]:
        """Resolve handle to DID.

        Uses DNS and HTTP to resolve handle to DID. The first successful result will be returned.

        Resolve order: DNS -> HTTP.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID or ``None`` if handle not found.
        """
        dns_resolve = self.resolve_dns(handle)
        if dns_resolve:
            return dns_resolve

        http_resolve = self.resolve_http(handle)
        if http_resolve:
            return http_resolve

        # TODO(MarshalX): add resolve DNS backup nameservers
        return None

    def ensure_resolve(self, handle: str) -> str:
        """Ensure handle is resolved to DID.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID.

        Raises:
            :obj:`DidNotFoundError`: Handle not found.
        """
        did = self.resolve(handle)
        if not did:
            raise DidNotFoundError(f'Unable to resolve handle: {handle}')

        return did

    def resolve_dns(self, handle: str) -> t.Optional[str]:
        """Resolve handle to DID using DNS.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID or ``None`` if handle not found.
        """
        if not is_handle(handle):
            return None

        try:
            answers = self._dns_resolver.resolve(self._get_qname(handle), _ATPROTO_RECORD_TYPE, lifetime=self._timeout)
        except DNSException:
            return None

        return self._find_text_record(answers)

    def resolve_http(self, handle: str) -> t.Optional[str]:
        """Resolve handle to DID using HTTP.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID or ``None`` if handle not found.
        """
        if not is_handle(handle):
            return None

        try:
            response = self._http_client.request('GET', self._get_well_known_url(handle))
        except HttpRequestError:
            return None

        return self._get_did_from_response(response)


class AsyncHandleResolver(_HandleResolverBase):
    """Asynchronous Handle Resolver.

    Args:
        timeout: Request timeout.
        backup_nameservers: Backup nameservers (for DNS resolve).
        allow_private_network: Also request handles that are hosts of a private network.
    """

    def __init__(
        self,
        timeout: t.Optional[float] = None,
        backup_nameservers: t.Optional[t.List[str]] = None,
        *,
        allow_private_network: bool = False,
    ) -> None:
        self._timeout = timeout
        self._backup_nameservers = backup_nameservers  # TODO(MarshalX): implement

        self._dns_resolver = dns.asyncresolver
        self._http_client = AsyncHttpClient(
            timeout=DEFAULT_TIMEOUT if timeout is None else timeout, allow_private_network=allow_private_network
        )

    async def resolve(self, handle: str) -> t.Optional[str]:
        """Resolve handle to DID.

        Uses DNS and HTTP to resolve handle to DID. The first successful result will be returned.

        Resolve order: DNS -> HTTP.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID or ``None`` if handle not found.
        """
        dns_resolve = await self.resolve_dns(handle)
        if dns_resolve:
            return dns_resolve

        http_resolve = await self.resolve_http(handle)
        if http_resolve:
            return http_resolve

        # TODO(MarshalX): add resolve DNS backup nameservers
        return None

    async def ensure_resolve(self, handle: str) -> str:
        """Ensure handle is resolved to DID.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID.

        Raises:
            :obj:`DidNotFoundError`: Handle not found.
        """
        did = await self.resolve(handle)
        if not did:
            raise DidNotFoundError(f'Unable to resolve handle: {handle}')

        return did

    async def resolve_dns(self, handle: str) -> t.Optional[str]:
        """Resolve handle to DID using DNS.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID or ``None`` if handle not found.
        """
        if not is_handle(handle):
            return None

        try:
            answers = await self._dns_resolver.resolve(
                self._get_qname(handle), _ATPROTO_RECORD_TYPE, lifetime=self._timeout
            )
        except DNSException:
            return None

        return self._find_text_record(answers)

    async def resolve_http(self, handle: str) -> t.Optional[str]:
        """Resolve handle to DID using HTTP.

        Args:
            handle: Handle.

        Returns:
            :obj:`str`: DID or ``None`` if handle not found.
        """
        if not is_handle(handle):
            return None

        try:
            response = await self._http_client.request('GET', self._get_well_known_url(handle))
        except HttpRequestError:
            return None

        return self._get_did_from_response(response)
