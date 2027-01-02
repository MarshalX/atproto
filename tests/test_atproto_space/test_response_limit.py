import typing as t

import httpx
import pytest
import typing_extensions as te
from atproto_client.exceptions import ResponseTooLargeError
from atproto_client.request import AsyncRequest, Request
from atproto_core.exceptions import InvalidStarError
from atproto_space import AsyncSpaceClient, AsyncSpaceReader, SpaceClient, SpaceReader

from tests.test_atproto_space.fake_space import (
    ALICE_DID,
    BOB_DID,
    SPACE,
    FakeSpaceNetwork,
    async_fake_client,
    async_fake_id_resolver,
    build_network,
    delegation_token_provider,
    fake_client,
    fake_id_resolver,
)

_GET_BLOB = 'com.atproto.space.getBlob'
_GET_REPO = 'com.atproto.space.getRepo'
_LIST_RECORDS = 'com.atproto.space.listRecords'

_MIB = 1024 * 1024
_JSON_LIMIT = 16 * _MIB
_OWN_LIMIT = 2 * _MIB

_JSON_READS: t.Dict[str, t.Callable[[t.Any], t.Any]] = {
    'com.atproto.space.authorizeSpaceSync': lambda reader: reader.authorize(),
    'com.atproto.space.listWriters': lambda reader: reader.list_writers(),
    _LIST_RECORDS: lambda reader: reader.list_records(BOB_DID),
    'com.atproto.space.listBlobs': lambda reader: reader.list_blobs(BOB_DID),
    'com.atproto.space.getRecord': lambda reader: reader.get_record('com.example.note', 'a', BOB_DID),
    'com.atproto.space.getLatestCommit': lambda reader: reader.get_latest_commit(BOB_DID),
    'com.atproto.space.listRepoOps': lambda reader: reader.list_repo_ops(BOB_DID),
}


class _Body(httpx.SyncByteStream, httpx.AsyncByteStream):
    """Body of 1 MiB parts that knows how many of them were read."""

    def __init__(self, size: int) -> None:
        self._size = size
        self.read_count = 0

    @te.override
    def __iter__(self) -> t.Iterator[bytes]:
        for _ in range(self._size):
            self.read_count += 1
            yield b' ' * _MIB

    @te.override
    async def __aiter__(self) -> t.AsyncIterator[bytes]:
        for chunk in self:
            yield chunk


@pytest.fixture
def network() -> FakeSpaceNetwork:
    return build_network()


def _serve(network: FakeSpaceNetwork, nsid: str, size: int = 20) -> _Body:
    body = _Body(size)
    content_type = 'application/octet-stream' if nsid in (_GET_BLOB, _GET_REPO) else 'application/json'
    network.forced_responses[nsid] = [httpx.Response(200, headers={'content-type': content_type}, stream=body)]

    return body


def _make_reader(network: FakeSpaceNetwork) -> SpaceReader:
    return SpaceReader(
        SPACE,
        delegation_token_provider=delegation_token_provider(network, ALICE_DID),
        id_resolver=fake_id_resolver(network),
        request=Request(transport=network.transport),
    )


def _make_async_reader(network: FakeSpaceNetwork) -> AsyncSpaceReader:
    return AsyncSpaceReader(
        SPACE,
        delegation_token_provider=delegation_token_provider(network, ALICE_DID),
        id_resolver=async_fake_id_resolver(network),
        request=AsyncRequest(transport=network.async_transport),
    )


@pytest.mark.parametrize('nsid', _JSON_READS)
def test_large_json_is_abandoned(network: FakeSpaceNetwork, nsid: str) -> None:
    body = _serve(network, nsid)

    with pytest.raises(ResponseTooLargeError) as error:
        _JSON_READS[nsid](_make_reader(network))

    assert error.value.max_size == _JSON_LIMIT
    assert body.read_count == 17


@pytest.mark.asyncio
@pytest.mark.parametrize('nsid', _JSON_READS)
async def test_large_json_is_abandoned_async(network: FakeSpaceNetwork, nsid: str) -> None:
    body = _serve(network, nsid)

    with pytest.raises(ResponseTooLargeError) as error:
        await _JSON_READS[nsid](_make_async_reader(network))

    assert error.value.max_size == _JSON_LIMIT
    assert body.read_count == 17


def test_client_abandons_large_json_of_another_account(network: FakeSpaceNetwork) -> None:
    client = fake_client(network, network.accounts[ALICE_DID])
    space = SpaceClient(
        client, SPACE, id_resolver=fake_id_resolver(network), request=Request(transport=network.transport)
    )
    body = _serve(network, _LIST_RECORDS)

    with pytest.raises(ResponseTooLargeError):
        space.list_records(BOB_DID)

    assert body.read_count == 17


@pytest.mark.asyncio
async def test_client_abandons_large_json_of_another_account_async(network: FakeSpaceNetwork) -> None:
    client = await async_fake_client(network, network.accounts[ALICE_DID])
    space = AsyncSpaceClient(
        client,
        SPACE,
        id_resolver=async_fake_id_resolver(network),
        request=AsyncRequest(transport=network.async_transport),
    )
    body = _serve(network, _LIST_RECORDS)

    with pytest.raises(ResponseTooLargeError):
        await space.list_records(BOB_DID)

    assert body.read_count == 17


def test_files_are_not_limited(network: FakeSpaceNetwork) -> None:
    blob = b' ' * 20 * _MIB
    network.put_record(SPACE, BOB_DID, 'com.example.note', 'a', {'$type': 'com.example.note'})
    cid = network.add_blob(SPACE, BOB_DID, blob)
    _serve(network, _GET_BLOB)
    archive = _serve(network, _GET_REPO)
    reader = _make_reader(network)

    assert reader.get_blob(cid, BOB_DID) == blob
    with pytest.raises(InvalidStarError):
        reader.get_repo(BOB_DID)

    assert archive.read_count == 20


@pytest.mark.asyncio
async def test_files_are_not_limited_async(network: FakeSpaceNetwork) -> None:
    blob = b' ' * 20 * _MIB
    network.put_record(SPACE, BOB_DID, 'com.example.note', 'a', {'$type': 'com.example.note'})
    cid = network.add_blob(SPACE, BOB_DID, blob)
    _serve(network, _GET_BLOB)
    archive = _serve(network, _GET_REPO)
    reader = _make_async_reader(network)

    assert await reader.get_blob(cid, BOB_DID) == blob
    with pytest.raises(InvalidStarError):
        await reader.get_repo(BOB_DID)

    assert archive.read_count == 20


@pytest.mark.parametrize('nsid', [_GET_REPO, _LIST_RECORDS])
def test_limit_of_the_request_applies_to_every_response(network: FakeSpaceNetwork, nsid: str) -> None:
    body = _serve(network, nsid)
    reader = _make_reader(network)
    reader.request.set_max_response_size_source(lambda: _OWN_LIMIT)

    with pytest.raises(ResponseTooLargeError) as error:
        reader.get_repo(BOB_DID) if nsid == _GET_REPO else reader.list_records(BOB_DID)

    assert error.value.max_size == _OWN_LIMIT
    assert body.read_count == 3


@pytest.mark.asyncio
@pytest.mark.parametrize('nsid', [_GET_REPO, _LIST_RECORDS])
async def test_limit_of_the_request_applies_to_every_response_async(network: FakeSpaceNetwork, nsid: str) -> None:
    body = _serve(network, nsid)
    reader = _make_async_reader(network)
    reader.request.set_max_response_size_source(lambda: _OWN_LIMIT)

    with pytest.raises(ResponseTooLargeError) as error:
        await (reader.get_repo(BOB_DID) if nsid == _GET_REPO else reader.list_records(BOB_DID))

    assert error.value.max_size == _OWN_LIMIT
    assert body.read_count == 3
