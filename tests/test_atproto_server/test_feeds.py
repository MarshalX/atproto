import typing as t

import pytest
from atproto import models
from atproto_client.exceptions import BadRequestError, UnauthorizedError
from atproto_server import AsyncXrpcServer, Context, XrpcServer
from atproto_server.auth import AsyncServiceAuth, ServiceCredentials
from atproto_server.exceptions import InvalidRequestError
from atproto_server.feeds import AsyncFeedAuth, AsyncFeedGenerator, FeedAuth, FeedGenerator
from atproto_testing import Identities, test_client

from tests.test_atproto_server.helpers import AnyServer, call, make_request, read_json, returning

_POST = 'at://did:plc:abc/app.bsky.feed.post/1'
_FEED = 'at://did:plc:abc/app.bsky.feed.generator/dogs'
_SKELETON_NSID = 'app.bsky.feed.getFeedSkeleton'
_DESCRIBE_NSID = 'app.bsky.feed.describeFeedGenerator'

_Params = models.AppBskyFeedGetFeedSkeleton.ServerParams
_Response = models.AppBskyFeedGetFeedSkeleton.Response
_Generator = t.Union[t.Type[FeedGenerator[t.Any]], t.Type[AsyncFeedGenerator[t.Any]]]


class _Database:
    calls: t.ClassVar[t.List[t.Tuple[t.Optional[str], int]]] = []

    async def cat_posts(self, cursor: t.Optional[str], limit: int) -> t.Tuple[t.List[str], str]:
        self.calls.append((cursor, limit))
        return [_POST], 'next'


db = _Database()

DID = 'did:web:feed.example.com'
auth = AsyncServiceAuth(audience=[f'{DID}#bsky_fg', DID])
feeds = AsyncFeedGenerator(service_did=DID, auth=auth.optional())


@feeds.feed('at://did:plc:abc/app.bsky.feed.generator/cats')
async def cats(
    params: models.AppBskyFeedGetFeedSkeleton.ServerParams,
    ctx: Context['ServiceCredentials | None'],
) -> models.AppBskyFeedGetFeedSkeleton.Response:
    posts, cursor = await db.cat_posts(params.cursor, params.limit)
    return models.AppBskyFeedGetFeedSkeleton.Response(
        feed=[models.AppBskyFeedDefs.SkeletonFeedPost(post=uri) for uri in posts],
        cursor=cursor,
    )


server = AsyncXrpcServer()
server.include(feeds)
app = server.asgi()


@pytest.mark.asyncio
async def test_example_of_the_guide() -> None:
    client = test_client(server)

    page = await client.app.bsky.feed.get_feed_skeleton(
        {'feed': 'at://did:plc:abc/app.bsky.feed.generator/cats', 'cursor': 'here'}
    )

    assert [item.post for item in page.feed] == [_POST]
    assert page.cursor == 'next'
    assert db.calls[-1] == ('here', 50)


@pytest.fixture(params=[(FeedGenerator, XrpcServer), (AsyncFeedGenerator, AsyncXrpcServer)], ids=['sync', 'async'])
def kinds(request: pytest.FixtureRequest) -> t.Tuple[t.Any, t.Any]:
    kinds: t.Tuple[t.Any, t.Any] = request.param
    return kinds


def _create_server(kinds: t.Tuple[t.Any, t.Any], handler: t.Callable[..., t.Any], **kwargs: t.Any) -> AnyServer:
    generator, server_type = kinds
    feeds = generator(service_did=DID, **kwargs)
    feeds.feed(_FEED)(handler)

    server: AnyServer = server_type()
    server.include(feeds)
    return server


def _show_viewer(params: _Params, ctx: Context[t.Optional[ServiceCredentials]]) -> _Response:
    return _Response(feed=[], cursor=ctx.auth.did if ctx.auth else 'nobody')


def test_handler_gets_typed_parameters(kinds: t.Tuple[t.Any, t.Any]) -> None:
    received: t.List[_Params] = []

    def dogs(params: _Params, ctx: Context[None]) -> _Response:
        received.append(params)
        return _Response(feed=[models.AppBskyFeedDefs.SkeletonFeedPost(post=_POST)], req_id='request-1')

    server = _create_server(kinds, dogs)
    response = call(server, _SKELETON_NSID, f'feed={_FEED}&limit=7&cursor=a%3A%3Ab')

    assert response.status == 200
    assert read_json(response)['reqId'] == 'request-1'
    assert read_json(response)['feed'][0]['post'] == _POST
    assert (received[0].limit, received[0].cursor) == (7, 'a::b')


@pytest.mark.parametrize('query', [f'feed={_FEED}&limit=0', f'feed={_FEED}&limit=101', f'feed={_FEED}&limit=a', ''])
def test_malformed_parameters(kinds: t.Tuple[t.Any, t.Any], query: str) -> None:
    response = call(_create_server(kinds, returning(None)), _SKELETON_NSID, query)

    assert (response.status, read_json(response)['error']) == (400, 'InvalidRequest')


def test_malformed_cursor(kinds: t.Tuple[t.Any, t.Any]) -> None:
    def dogs(params: _Params, ctx: Context[None]) -> _Response:
        raise InvalidRequestError('Malformed cursor')

    response = call(_create_server(kinds, dogs), _SKELETON_NSID, f'feed={_FEED}&cursor=x')

    assert response.status == 400
    assert read_json(response) == {'error': 'InvalidRequest', 'message': 'Malformed cursor'}


@pytest.mark.parametrize('uri', [f'{_FEED}2', 'at://alice.test/app.bsky.feed.generator/dogs'])
def test_unknown_feed(kinds: t.Tuple[t.Any, t.Any], uri: str) -> None:
    response = call(_create_server(kinds, returning(None)), _SKELETON_NSID, f'feed={uri}')

    assert (response.status, read_json(response)['error']) == (400, 'UnknownFeed')


def test_description(kinds: t.Tuple[t.Any, t.Any]) -> None:
    server = _create_server(
        kinds, returning(None), privacy_policy='https://example.com/privacy', terms_of_service='https://example.com/tos'
    )
    description = read_json(call(server, _DESCRIBE_NSID))

    assert description['did'] == DID
    assert [feed['uri'] for feed in description['feeds']] == [_FEED]
    assert description['links']['privacyPolicy'] == 'https://example.com/privacy'
    assert description['links']['termsOfService'] == 'https://example.com/tos'


def test_description_needs_no_auth(kinds: t.Tuple[t.Any, t.Any]) -> None:
    auth: t.Any = FeedAuth(DID) if kinds[0] is FeedGenerator else AsyncFeedAuth(DID)
    server = _create_server(kinds, returning(None), auth=auth)

    assert 'links' not in read_json(call(server, _DESCRIBE_NSID))
    assert call(server, _SKELETON_NSID, f'feed={_FEED}').status == 401


def test_did_document(kinds: t.Tuple[t.Any, t.Any]) -> None:
    server = _create_server(kinds, returning(None))
    handler = server.http_routes['/.well-known/did.json']

    assert read_json(handler(make_request('')))['service'] == [
        {'id': '#bsky_fg', 'type': 'BskyFeedGenerator', 'serviceEndpoint': 'https://feed.example.com'}
    ]


def test_did_document_is_not_served(kinds: t.Tuple[t.Any, t.Any]) -> None:
    generator, _ = kinds

    assert not generator(service_did='did:plc:abc').http_routes
    assert not generator(service_did=DID, did_document=False).http_routes


@pytest.mark.parametrize('service_did', ['', 'feed.example.com', f'{DID}#bsky_fg', 'did:web:example.com:path'])
def test_malformed_service_did(kinds: t.Tuple[t.Any, t.Any], service_did: str) -> None:
    with pytest.raises(ValueError, match='is not a'):
        kinds[0](service_did=service_did)


@pytest.mark.parametrize(
    'uri',
    [
        '',
        'cats',
        'did:plc:abc/app.bsky.feed.generator/cats',
        'at://alice.test/app.bsky.feed.generator/cats',
        'at://did:plc:abc/app.bsky.feed.post/cats',
        'at://did:plc:abc/app.bsky.feed.generator',
        'at://did:plc:abc/app.bsky.feed.generator/cats/',
        'at://did:plc:abc/app.bsky.feed.generator/cats#a',
        'at://did:plc:abcde.../app.bsky.feed.generator/example-fid-name...?a=b',
    ],
)
def test_malformed_feed_uri(kinds: t.Tuple[t.Any, t.Any], uri: str) -> None:
    with pytest.raises(ValueError, match=r'is not an AT URI|must be registered with the DID|must look like'):
        kinds[0](service_did=DID).feed(uri)


def test_registration(kinds: t.Tuple[t.Any, t.Any]) -> None:
    generator, server_type = kinds
    feeds = generator(service_did=DID)
    feeds.feed(_FEED)(returning(None))

    with pytest.raises(ValueError, match='already registered'):
        feeds.feed(_FEED)(returning(None))
    with pytest.raises(TypeError, match='must take'):
        feeds.feed(f'{_FEED}2')(lambda: None)

    server_type().include(feeds)
    with pytest.raises(RuntimeError, match='already included'):
        feeds.feed(f'{_FEED}2')(returning(None))


def test_synchronous_generator_refuses_asynchronous_handlers() -> None:
    async def dogs(params: _Params, ctx: Context[None]) -> _Response:
        return _Response(feed=[])

    with pytest.raises(TypeError, match='needs AsyncFeedGenerator'):
        FeedGenerator(service_did=DID).feed(_FEED)(t.cast('t.Any', dogs))


@pytest.mark.parametrize('audience', [DID, f'{DID}#bsky_fg'])
def test_viewer(audience: str) -> None:
    identities = Identities()
    alice = identities.create('alice.test')
    server = _create_server(
        (FeedGenerator, XrpcServer), _show_viewer, auth=FeedAuth(DID, resolver=identities.resolver).optional()
    )
    token = alice.create_service_token(audience, _SKELETON_NSID)

    response = call(server, _SKELETON_NSID, f'feed={_FEED}', headers={'authorization': f'Bearer {token}'})

    assert read_json(response)['cursor'] == alice.did


@pytest.mark.parametrize('audience', [DID, f'{DID}#bsky_fg'])
def test_viewer_async(audience: str) -> None:
    identities = Identities()
    alice = identities.create('alice.test')
    auth = AsyncFeedAuth(DID, resolver=identities.async_resolver).optional()
    server = _create_server((AsyncFeedGenerator, AsyncXrpcServer), _show_viewer, auth=auth)
    token = alice.create_service_token(audience, _SKELETON_NSID)

    response = call(server, _SKELETON_NSID, f'feed={_FEED}', headers={'authorization': f'Bearer {token}'})

    assert read_json(response)['cursor'] == alice.did


def test_missing_and_unacceptable_tokens() -> None:
    identities = Identities()
    alice = identities.create('alice.test')
    server = _create_server(
        (FeedGenerator, XrpcServer), _show_viewer, auth=FeedAuth(DID, resolver=identities.resolver).optional()
    )
    tokens = [
        'bad',
        alice.create_service_token('did:web:other.example.com', _SKELETON_NSID),
        alice.create_service_token(DID, 'app.bsky.feed.getFeed'),
        alice.create_service_token(DID, _SKELETON_NSID, lifetime=-60),
    ]

    assert read_json(call(server, _SKELETON_NSID, f'feed={_FEED}'))['cursor'] == 'nobody'
    for token in tokens:
        response = call(server, _SKELETON_NSID, f'feed={_FEED}', headers={'authorization': f'Bearer {token}'})
        assert response.status == 401


def test_tokens_are_ignored_by_default(kinds: t.Tuple[t.Any, t.Any]) -> None:
    server = _create_server(kinds, _show_viewer)
    response = call(server, _SKELETON_NSID, f'feed={_FEED}', headers={'authorization': 'Bearer bad'})

    assert read_json(response)['cursor'] == 'nobody'


def test_interactions() -> None:
    received: t.List[t.Tuple[str, t.Optional[str]]] = []
    feeds = FeedGenerator(service_did=DID, auth=FeedAuth(DID))

    @feeds.procedure(models.AppBskyFeedSendInteractions)
    def save_interactions(
        data: models.AppBskyFeedSendInteractions.ServerData, ctx: Context[ServiceCredentials]
    ) -> models.AppBskyFeedSendInteractions.Response:
        received.extend((ctx.auth.did, interaction.item) for interaction in data.interactions)
        return models.AppBskyFeedSendInteractions.Response()

    server = XrpcServer()
    server.include(feeds)
    alice = Identities().create('alice.test')
    data = models.AppBskyFeedSendInteractions.Data(interactions=[models.AppBskyFeedDefs.Interaction(item=_POST)])

    test_client(server, as_=alice).app.bsky.feed.send_interactions(data)
    with pytest.raises(UnauthorizedError):
        test_client(server).app.bsky.feed.send_interactions(data)

    assert received == [(alice.did, _POST)]


def test_unknown_feed_through_the_client() -> None:
    server = _create_server((FeedGenerator, XrpcServer), returning(None))

    with pytest.raises(BadRequestError, match='UnknownFeed'):
        test_client(server).app.bsky.feed.get_feed_skeleton({'feed': f'{_FEED}2'})
