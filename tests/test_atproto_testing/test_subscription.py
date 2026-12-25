import typing as t

import pytest
from atproto_client import models
from atproto_client.exceptions import BadRequestError, UnauthorizedError
from atproto_core.cid import CID
from atproto_server import AsyncXrpcServer, Context, XrpcResponse, XrpcServer
from atproto_server.auth import AsyncServiceAuth, ServiceAuth, ServiceCredentials
from atproto_server.exceptions import InvalidRequestError
from atproto_subscription.exceptions import SubscriptionError
from atproto_testing import Identities, subscribe
from pydantic import ValidationError

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import returning

AUDIENCE: t.Final = 'did:web:labeler.test#atproto_labeler'
CID_TEXT: t.Final = 'bafyreidfayvfuwqa7qlnopdjiqrxzs6blmoeu4rujcjtnci5beludirz2a'

LABELS: t.Final = models.ComAtprotoLabelSubscribeLabels
REPOS: t.Final = models.ComAtprotoSyncSubscribeRepos


def _create_labels(cursor: int) -> LABELS.Labels:
    label = models.ComAtprotoLabelDefs.Label(
        cts='2026-01-01T00:00:00.000Z', src='did:plc:alice', uri='did:plc:bob', val='spam', sig=b'\x00\xff'
    )
    return LABELS.Labels(seq=cursor, labels=[label])


def test_messages_of_a_sync_server() -> None:
    server = XrpcServer()
    closed: t.List[bool] = []

    @server.subscription(LABELS)
    def subscribe_labels(params: LABELS.ServerParams, ctx: Context[None]) -> t.Iterator[LABELS.Labels]:
        cursor = params.cursor or 0
        try:
            while True:
                cursor += 1
                yield _create_labels(cursor)
        finally:
            closed.append(ctx.cancelled)

    messages = subscribe(server, LABELS, {'cursor': 5})
    assert [next(messages), next(messages)] == [_create_labels(6), _create_labels(7)]
    messages.close()
    assert closed == [True]


@pytest.mark.asyncio
async def test_messages_of_an_async_server(identities: Identities) -> None:
    server = AsyncXrpcServer()
    alice = identities.create('alice.test')

    @server.subscription(REPOS, auth=AsyncServiceAuth(AUDIENCE))
    async def subscribe_repos(
        params: REPOS.ServerParams, ctx: Context[ServiceCredentials]
    ) -> t.AsyncIterator[REPOS.Sync]:
        yield REPOS.Sync(blocks=b'', did=ctx.auth.did, rev='3kabcdefghijk', seq=1, time='2026-01-01T00:00:00.000Z')

    messages = [message async for message in subscribe(server, REPOS, REPOS.Params(cursor=0), as_=alice)]
    assert [message.did for message in messages if isinstance(message, REPOS.Sync)] == [alice.did]

    with pytest.raises(UnauthorizedError):
        await subscribe(server, REPOS).__anext__()


def test_links_are_decoded() -> None:
    commit = REPOS.Commit(
        blobs=[],
        blocks=b'',
        commit=CID.decode(CID_TEXT),
        ops=[],
        rebase=False,
        repo='did:plc:alice',
        rev='3kabcdefghijk',
        seq=1,
        time='2026-01-01T00:00:00.000Z',
        too_big=False,
    )
    server = XrpcServer()
    server.add(REPOS, returning(iter([commit])))

    (received,) = subscribe(server, REPOS)
    assert isinstance(received, REPOS.Commit)
    assert str(received.commit) == CID_TEXT


def test_null_in_a_message_is_refused() -> None:
    label = {
        'cts': '2026-01-01T00:00:00.000Z',
        'src': 'did:plc:alice',
        'uri': 'did:plc:bob',
        'val': 'spam',
        'neg': None,
    }
    server = XrpcServer()
    server.add(
        LABELS, returning(iter([{'$type': 'com.atproto.label.subscribeLabels#labels', 'seq': 1, 'labels': [label]}]))
    )

    with pytest.raises(ValidationError, match='should not be null'):
        next(subscribe(server, LABELS))


def test_json_framing() -> None:
    server = XrpcServer(prefix_auth=ServiceAuth(AUDIENCE).optional())
    server.add(lexicons.SUBSCRIBE_JSON, returning(iter([lexicons.Notice(seq=1)])))

    assert list(subscribe(server, lexicons.SUBSCRIBE_JSON)) == [lexicons.Notice(seq=1)]


@pytest.mark.parametrize('subprotocol', ['xrpc.v0.cbor', 'xrpc.v1.json'])
def test_errors(subprotocol: str) -> None:
    server = XrpcServer()

    def fail(params: lexicons.KindParams, ctx: Context[None]) -> t.Iterator[t.Any]:
        yield {'$type': 'com.example.subscribe#other'} if params.kind == 'unknown' else lexicons.Event(seq=1)
        raise InvalidRequestError('Cursor in the future', error='FutureCursor')

    server.add(lexicons.SUBSCRIBE, fail)
    headers = {'sec-websocket-protocol': subprotocol}
    messages = subscribe(server, lexicons.SUBSCRIBE, {'kind': 'a'}, headers=headers)

    assert next(messages) == lexicons.Event(seq=1)
    with pytest.raises(SubscriptionError, match='FutureCursor'):
        next(messages)
    with pytest.raises(ValueError, match='#other'):
        next(subscribe(server, lexicons.SUBSCRIBE, {'kind': 'unknown'}, headers=headers))
    with pytest.raises(BadRequestError):
        next(subscribe(server, lexicons.SUBSCRIBE))


def test_answer_of_middleware_is_not_a_subscription() -> None:
    server = XrpcServer()
    server.middleware(returning(XrpcResponse(204)))
    server.add(lexicons.SUBSCRIBE, returning(iter(())))

    with pytest.raises(SubscriptionError, match='204'):
        next(subscribe(server, lexicons.SUBSCRIBE, {'kind': 'a'}))
