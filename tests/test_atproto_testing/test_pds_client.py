"""The high-level clients of the SDK on the in-memory PDS."""

import typing as t

import pytest
import pytest_asyncio
from atproto_client import SessionEvent, models
from atproto_client.exceptions import BadRequestError, UnauthorizedError
from atproto_testing import Account, MemoryPds

from tests.test_atproto_testing.pds_helpers import AnyClient, finish

_PNG: t.Final = b'\x89PNG\r\n\x1a\n' + bytes(16)


@pytest.fixture
def pds() -> MemoryPds:
    return MemoryPds()


@pytest.fixture
def alice(pds: MemoryPds) -> Account:
    return pds.create_account('alice.test', email='Alice@example.com')


@pytest_asyncio.fixture(params=['sync', 'async'])
async def client(request: pytest.FixtureRequest, pds: MemoryPds) -> AnyClient:
    return pds.client() if request.param == 'sync' else pds.async_client()


@pytest.mark.asyncio
async def test_posts(pds: MemoryPds, alice: Account, client: AnyClient) -> None:
    profile = await finish(client.login(alice.handle, alice.password))
    assert (profile.did, profile.handle, profile.posts_count) == (alice.did, 'alice.test', 0)

    root = await finish(client.send_post('Hello'))
    ref = models.create_strong_ref(root)
    reply = await finish(client.send_post('Hi', reply_to=models.AppBskyFeedPost.ReplyRef(root=ref, parent=ref)))

    found = await finish(client.get_post(reply.uri.rpartition('/')[2]))
    assert (found.uri, found.cid, found.value.text) == (reply.uri, reply.cid, 'Hi')
    assert found.value.reply.parent.uri == root.uri

    assert await finish(client.delete_post(root.uri))
    records = await finish(client.app.bsky.feed.post.list(alice.did))
    assert list(records.records) == [reply.uri]


@pytest.mark.asyncio
async def test_likes(pds: MemoryPds, alice: Account, client: AnyClient) -> None:
    await finish(client.login(alice.handle, alice.password))
    post = await finish(client.send_post('Hello'))

    first = await finish(client.like(post.uri, post.cid))
    second = await finish(client.like(post.uri, post.cid))
    records = await finish(client.app.bsky.feed.like.list(alice.did))
    assert list(records.records) == [second.uri] != [first.uri]

    assert await finish(client.unlike(second.uri))
    records = await finish(client.app.bsky.feed.like.list(alice.did))
    assert not records.records


@pytest.mark.asyncio
async def test_images(alice: Account, client: AnyClient) -> None:
    await finish(client.login(alice.handle, alice.password))
    post = await finish(client.send_image('Look', _PNG, 'A picture'))

    found = await finish(client.get_post(post.uri.rpartition('/')[2]))
    image = found.value.embed.images[0].image
    assert (image.mime_type, image.size) == ('image/png', len(_PNG))

    params = {'did': alice.did, 'cid': str(image.cid)}
    assert await finish(client.com.atproto.sync.get_blob(params)) == _PNG


@pytest.mark.asyncio
async def test_session_is_refreshed_before_it_expires(alice: Account, client: AnyClient, pds: MemoryPds) -> None:
    pds.access_lifetime = 60
    events: t.List[SessionEvent] = []
    client.on_session_change(lambda event, _: events.append(event))
    await finish(client.login(alice.email, alice.password, fetch_bsky_profile=False))
    pds.access_lifetime = 3600
    before = client.export_session_string()

    for _ in range(2):
        assert (await finish(client.com.atproto.server.get_session())).did == alice.did

    assert events == [SessionEvent.CREATE, SessionEvent.REFRESH]
    assert client.export_session_string() != before


@pytest.mark.asyncio
async def test_exported_session(alice: Account, client: AnyClient, pds: MemoryPds) -> None:
    await finish(client.login(alice.handle, alice.password))
    other = pds.client()

    other.login(session_string=client.export_session_string())
    assert other.send_post('Hello').uri.startswith(f'at://{alice.did}/')


@pytest.mark.asyncio
async def test_refusals(alice: Account, client: AnyClient) -> None:
    with pytest.raises(UnauthorizedError, match='Invalid identifier or password'):
        await finish(client.login(alice.handle, 'wrong'))
    with pytest.raises(UnauthorizedError, match='Invalid identifier or password'):
        await finish(client.login('bob.test', alice.password))
    with pytest.raises(UnauthorizedError, match='AuthMissing'):
        await finish(client.com.atproto.server.get_session())
    with pytest.raises(BadRequestError, match='HandleNotFound'):
        await finish(client.resolve_handle('bob.test'))


@pytest.mark.asyncio
async def test_descriptions(alice: Account, client: AnyClient) -> None:
    server = await finish(client.com.atproto.server.describe_server())
    assert (server.did, server.available_user_domains) == (MemoryPds.did, ['.test'])
    assert (await finish(client.resolve_handle('alice.test'))).did == alice.did

    await finish(client.login(alice.handle, alice.password))
    await finish(client.send_post('Hello'))
    repo = await finish(client.com.atproto.repo.describe_repo({'repo': 'alice.test'}))
    assert (repo.did, repo.collections, repo.handle_is_correct) == (alice.did, ['app.bsky.feed.post'], True)
    assert repo.did_doc['service'][0]['serviceEndpoint'] == 'https://pds.test'
