import asyncio
import time
import typing as t

import httpx
import pytest
from atproto_core._guarded_transport import use_deadline
from atproto_identity.did.resolvers.plc_resolver import AsyncDidPlcResolver, DidPlcResolver

_DID = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'


@pytest.mark.usefixtures('clock')
@pytest.mark.parametrize('is_async', [False, True])
def test_outer_deadline_shortens_the_timeout(is_async: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    timeouts: t.List[float] = []

    def handle(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions['timeout']['read'])
        return httpx.Response(404)

    transport = httpx.MockTransport(handle)

    def resolve() -> object:
        if is_async:
            resolver = AsyncDidPlcResolver('https://plc.example.com', timeout=60)
            monkeypatch.setattr(resolver, '_client', httpx.AsyncClient(transport=transport))
            return asyncio.run(resolver.resolve(_DID))

        sync_resolver = DidPlcResolver('https://plc.example.com', timeout=60)
        monkeypatch.setattr(sync_resolver, '_client', httpx.Client(transport=transport))
        return sync_resolver.resolve(_DID)

    assert resolve() is None
    with use_deadline(time.monotonic() + 5):
        assert resolve() is None

    assert timeouts == [60, 5]
