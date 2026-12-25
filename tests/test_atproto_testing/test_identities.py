import asyncio
import subprocess
import sys
import typing as t

import pytest
from atproto_client import models
from atproto_client.exceptions import UnauthorizedError
from atproto_identity.exceptions import DidNotFoundError
from atproto_server import AsyncXrpcServer, Context, XrpcRequest, XrpcServer
from atproto_server.auth import AdminAuth, AsyncServiceAuth, Auth, ServiceAuth, ServiceCredentials, any_of
from atproto_testing import Identities, test_client

CATS: t.Final = 'at://did:plc:abc/app.bsky.feed.generator/cats'
AUDIENCE: t.Final = 'did:web:feed.example.com#bsky_fg'
FEED: t.Final = models.AppBskyFeedGetFeedSkeleton

# resolves with the real network, as in an application
server = XrpcServer()


@server.query(FEED, auth=ServiceAuth(AUDIENCE))
def get_feed(params: FEED.ServerParams, ctx: Context[ServiceCredentials]) -> FEED.Response:
    posts = [f'at://{ctx.auth.did}/app.bsky.feed.post/{index}' for index in range(params.limit)]
    return FEED.Response(feed=[models.AppBskyFeedDefs.SkeletonFeedPost(post=uri) for uri in posts])


def test_cats(identities: Identities) -> None:
    alice = identities.create('alice.test')
    client = test_client(server, as_=alice)
    page = client.app.bsky.feed.get_feed_skeleton({'feed': CATS, 'limit': 5})
    assert len(page.feed) == 5
    assert page.feed[0].post.startswith(f'at://{alice.did}/')


def _get_did(ctx: Context[t.Any]) -> models.ComAtprotoServerGetSession.Response:
    did = 'did:plc:nobody' if ctx.auth is None else ctx.auth.did
    return models.ComAtprotoServerGetSession.Response(did=did, handle='alice.test')


@pytest.mark.asyncio
async def test_async_client(identities: Identities) -> None:
    alice = identities.create('alice.test')
    async_server = AsyncXrpcServer(prefix_auth=AsyncServiceAuth(['did:web:a.test', 'did:web:a.test#b']).optional())
    async_server.add(models.ComAtprotoServerGetSession, _get_did)

    named = await test_client(async_server, as_=alice).com.atproto.server.get_session()
    anonymous = await test_client(async_server).com.atproto.server.get_session()

    assert (named.did, anonymous.did) == (alice.did, 'did:plc:nobody')


def test_combined_authentication(identities: Identities) -> None:
    alice, bob = identities.create('alice.test'), identities.create('bob.test')
    service_auth = ServiceAuth(AUDIENCE).require(lambda caller: caller.did == alice.did)
    guarded = XrpcServer()
    guarded.add(models.ComAtprotoServerGetSession, _get_did, auth=any_of(AdminAuth('password'), service_auth))

    assert test_client(guarded, as_=alice).com.atproto.server.get_session().did == alice.did
    with pytest.raises(UnauthorizedError):
        test_client(guarded, as_=bob).com.atproto.server.get_session()


def test_only_service_auth_gets_tokens(identities: Identities) -> None:
    seen: t.List[t.Optional[str]] = []

    class RecordingAuth(Auth[None]):
        def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> None:
            seen.append(request.headers.get('authorization'))

    other = XrpcServer(prefix_auth=RecordingAuth())
    other.add(models.ComAtprotoServerGetSession, _get_did)
    test_client(other, as_=identities.create('alice.test')).com.atproto.server.get_session()

    assert seen == [None]


def test_token_of_another_identity_or_time_is_refused(identities: Identities) -> None:
    alice = identities.create('alice.test')
    stranger = Identities().create('stranger.test')
    explicit = XrpcServer(prefix_auth=ServiceAuth(AUDIENCE, resolver=identities.resolver))
    explicit.add(models.ComAtprotoServerGetSession, _get_did)
    nsid = 'com.atproto.server.getSession'

    def get_session(token: str) -> str:
        client = test_client(explicit, headers={'authorization': f'Bearer {token}'})
        return client.com.atproto.server.get_session().did

    assert get_session(alice.create_service_token(AUDIENCE, nsid)) == alice.did
    for token in (
        stranger.create_service_token(AUDIENCE, nsid),
        alice.create_service_token(AUDIENCE, nsid, lifetime=-60),
        alice.create_service_token('did:web:other.test', nsid),
        alice.create_service_token(AUDIENCE, 'com.example.other'),
    ):
        with pytest.raises(UnauthorizedError):
            get_session(token)


def test_documents(identities: Identities) -> None:
    alice = identities.create('alice.test', pds='https://pds.example')
    web = identities.create('web.test', did='did:web:web.test')

    assert alice.did == Identities().create('alice.test').did
    assert len(alice.did) == len('did:plc:') + 24
    assert (alice.did_doc.get_handle(), alice.did_doc.get_pds_endpoint()) == ('alice.test', 'https://pds.example')
    assert asyncio.run(identities.async_resolver.resolve_atproto_key(web.did)) == web.did_doc.get_did_key()
    assert alice.did_doc.get_did_key() != web.did_doc.get_did_key()
    with pytest.raises(DidNotFoundError):
        identities.resolver.ensure_resolve('did:plc:nobody')
    with pytest.raises(ValueError, match='already exists'):
        identities.create('alice.test')
    with pytest.raises(ValueError, match='not a DID'):
        identities.create('bob.test', did='bob')


def test_token_and_other_authentication_exclude_each_other(identities: Identities) -> None:
    with pytest.raises(ValueError, match='as_'):
        test_client(server, as_=identities.create('alice.test'), auth=t.cast('t.Any', object()))


def test_import_is_lazy_and_needs_no_pytest() -> None:
    code = (
        'import sys; sys.modules["pytest"] = None; import atproto_testing; '
        'assert "atproto_server" not in sys.modules; '
        'atproto_testing.test_client, atproto_testing.Identities, atproto_testing.subscribe'
    )
    subprocess.run([sys.executable, '-c', code], check=True)  # noqa: S603
