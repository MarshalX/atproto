import re
import typing as t

from atproto_core._safe_http import AsyncHttpClient, HttpClient, HttpRequestError, HttpResponse, UnsafeUrlError

from atproto_identity._http import DEFAULT_TIMEOUT, NOT_FOUND_STATUS_CODES
from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver, _BaseResolver, ensure_did
from atproto_identity.exceptions import DidWebResolverError, PoorlyFormattedDidError, UnsupportedDidWebPathError

if t.TYPE_CHECKING:
    from atproto_identity.cache.base_cache import AsyncDidBaseCache, DidBaseCache

_DID_DOC_PATH = '/.well-known/did.json'
_HOSTNAME_REGEX: t.Final = re.compile(r'(?=.{1,253}\Z)[a-zA-Z0-9_-]{1,63}(\.[a-zA-Z0-9_-]{1,63})*')
_LOCALHOST_REGEX: t.Final = re.compile(r'localhost(?:%3A(?P<port>[0-9]{1,5}))?', re.IGNORECASE)


class _DidWebResolverBase(_BaseResolver):
    @staticmethod
    def _get_url(did: str, allow_localhost: bool) -> str:
        ensure_did(did)

        _, _, host, *path = did.split(':')
        if path:
            raise UnsupportedDidWebPathError(f'Unsupported DID {did}')

        localhost = _LOCALHOST_REGEX.fullmatch(host) if allow_localhost else None
        if localhost:
            port = localhost.group('port')
            return f'http://localhost:{port or 80}{_DID_DOC_PATH}'

        if not _HOSTNAME_REGEX.fullmatch(host):
            raise PoorlyFormattedDidError(f'Invalid host in DID {did}')

        return f'https://{host}{_DID_DOC_PATH}'

    def _decode_response(self, did: str, response: HttpResponse) -> t.Optional[t.Dict[str, t.Any]]:
        if response.status_code in NOT_FOUND_STATUS_CODES:
            return None
        if not response.is_success:
            raise DidWebResolverError(f'Error resolving DID {did}: status code {response.status_code}')

        return self._decode_did_doc_json(did, response.content)


class DidWebResolver(_DidWebResolverBase, BaseResolver):
    def __init__(
        self,
        timeout: t.Optional[float] = None,
        cache: t.Optional['DidBaseCache'] = None,
        *,
        allow_localhost: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        super().__init__(cache)

        self._allow_localhost = allow_localhost
        self._client = HttpClient(
            allow_http=allow_localhost,
            timeout=DEFAULT_TIMEOUT if timeout is None else timeout,
            allow_private_network=allow_private_network,
        )

    def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        url = self._get_url(did, self._allow_localhost)

        try:
            response = self._client.request('GET', url)
        except UnsafeUrlError as e:
            raise DidWebResolverError(f'Host of DID {did} is not public') from e
        except HttpRequestError as e:
            raise DidWebResolverError(f'Error resolving DID {did}') from e

        return self._decode_response(did, response)


class AsyncDidWebResolver(_DidWebResolverBase, AsyncBaseResolver):
    def __init__(
        self,
        timeout: t.Optional[float] = None,
        cache: t.Optional['AsyncDidBaseCache'] = None,
        *,
        allow_localhost: bool = False,
        allow_private_network: bool = False,
    ) -> None:
        super().__init__(cache)

        self._allow_localhost = allow_localhost
        self._client = AsyncHttpClient(
            allow_http=allow_localhost,
            timeout=DEFAULT_TIMEOUT if timeout is None else timeout,
            allow_private_network=allow_private_network,
        )

    async def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        url = self._get_url(did, self._allow_localhost)

        try:
            response = await self._client.request('GET', url)
        except UnsafeUrlError as e:
            raise DidWebResolverError(f'Host of DID {did} is not public') from e
        except HttpRequestError as e:
            raise DidWebResolverError(f'Error resolving DID {did}') from e

        return self._decode_response(did, response)
