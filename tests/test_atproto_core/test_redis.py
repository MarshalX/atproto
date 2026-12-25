import asyncio
import typing as t

import pytest
from atproto_core._redis import connect, connect_async

_URL: t.Final = 'redis://127.0.0.1:1/0'


@pytest.fixture(autouse=True)
def redis() -> t.Any:
    return pytest.importorskip('redis.asyncio')


@pytest.fixture
def created(redis: t.Any, monkeypatch: pytest.MonkeyPatch) -> t.List[t.Any]:
    """Clients in the order in which they were made."""
    clients: t.List[t.Any] = []
    from_url = redis.from_url

    def create(url: str, **options: t.Any) -> t.Any:
        clients.append(from_url(url, **options))
        return clients[-1]

    monkeypatch.setattr(redis, 'from_url', create)
    return clients


def test_pool_belongs_to_the_loop_that_uses_it() -> None:
    client = connect_async(_URL)

    async def wait_for_the_pool() -> None:
        pool = client.connection_pool
        lock = getattr(pool, '_lock', None)
        if lock is None:
            pytest.skip('the pool of this version has no lock')

        async with lock:
            waiting = asyncio.ensure_future(lock.acquire())
            await asyncio.sleep(0)

        # a lock of another loop raises here
        assert await waiting

    asyncio.run(wait_for_the_pool())


def test_every_loop_has_one_client(created: t.List[t.Any]) -> None:
    client = connect_async(_URL, socket_timeout=3)
    assert created == []

    async def use() -> t.Sequence[t.Any]:
        async def get_pool() -> t.Any:
            return client.connection_pool

        return await asyncio.gather(get_pool(), get_pool())

    first, second = asyncio.run(use()), asyncio.run(use())
    assert first[0] is first[1]
    assert second[0] is second[1]
    assert first[0] is not second[0]
    assert len(created) == 2
    assert first[0].connection_kwargs['socket_timeout'] == 3
    # the client of a closed loop is not kept
    assert len(client._clients) == 1


def test_client_is_closed_and_made_again(created: t.List[t.Any]) -> None:
    client = connect_async(_URL)

    async def use() -> None:
        await client.aclose()
        assert created == []

        first = client.connection_pool
        await client.aclose()
        await client.aclose()
        assert client.connection_pool is not first

    asyncio.run(use())
    assert len(created) == 2


@pytest.mark.parametrize('create', [connect, connect_async])
def test_wrong_url_is_refused_at_once(create: t.Callable[[str], t.Any]) -> None:
    with pytest.raises(ValueError, match='scheme'):
        create('http://localhost')
