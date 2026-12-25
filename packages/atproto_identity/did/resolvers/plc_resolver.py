import typing as t

import httpx
from atproto_core._guarded_transport import get_time_left

from atproto_identity._http import NOT_FOUND_STATUS_CODES, REQUEST_ERRORS
from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver, ensure_did
from atproto_identity.exceptions import DidPlcResolverError

if t.TYPE_CHECKING:
    from atproto_identity.cache.base_cache import AsyncDidBaseCache, DidBaseCache


def _limit_timeout(timeout: t.Optional[float]) -> t.Optional[float]:
    return None if timeout is None else get_time_left(timeout)


class DidPlcResolver(BaseResolver):
    def __init__(
        self,
        plc_url: t.Optional[str] = None,
        timeout: t.Optional[float] = None,
        cache: t.Optional['DidBaseCache'] = None,
    ) -> None:
        super().__init__(cache)

        self._plc_url = plc_url
        self._timeout = timeout

        self._client = httpx.Client()

    def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        ensure_did(did)

        try:
            response = self._client.get(f'{self._plc_url}/{did}', timeout=_limit_timeout(self._timeout))

            if response.status_code in NOT_FOUND_STATUS_CODES:
                return None

            response.raise_for_status()
            return self._decode_did_doc_json(did, response.content)
        except REQUEST_ERRORS as e:
            raise DidPlcResolverError(f'Error resolving DID {did}') from e


class AsyncDidPlcResolver(AsyncBaseResolver):
    def __init__(
        self,
        plc_url: t.Optional[str] = None,
        timeout: t.Optional[float] = None,
        cache: t.Optional['AsyncDidBaseCache'] = None,
    ) -> None:
        super().__init__(cache)

        self._plc_url = plc_url
        self._timeout = timeout

        self._client = httpx.AsyncClient()

    async def resolve_without_validation(self, did: str) -> t.Optional[t.Dict[str, t.Any]]:
        ensure_did(did)

        try:
            response = await self._client.get(f'{self._plc_url}/{did}', timeout=_limit_timeout(self._timeout))

            if response.status_code in NOT_FOUND_STATUS_CODES:
                return None

            response.raise_for_status()
            return self._decode_did_doc_json(did, response.content)
        except REQUEST_ERRORS as e:
            raise DidPlcResolverError(f'Error resolving DID {did}') from e
