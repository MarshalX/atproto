"""The examples of the feed generator guide work as they are printed, without a network."""

import ast
import importlib
import re
import typing as t
from pathlib import Path

import atproto
import pytest
from atproto_client import models
from atproto_client.exceptions import BadRequestError, UnauthorizedError
from atproto_server import XrpcServer
from atproto_server.exceptions import InvalidRequestError
from atproto_server.feeds import FeedGenerator
from atproto_testing import Identities, MemoryPds, test_client

_GUIDE = Path(__file__).parents[2] / 'docs' / 'source' / 'guides' / 'feed-generator.md'
_EXAMPLES: t.List[str] = re.findall(r'```python\n(.*?)```', _GUIDE.read_text(encoding='UTF-8'), re.DOTALL)

_FEEDS = 'at://did:plc:abc/app.bsky.feed.generator'
_POST = 'at://did:plc:abc/app.bsky.feed.post/3kaaaaaaaaa22'


def _run_example(text: str, **names: object) -> t.Dict[str, t.Any]:
    (example,) = (example for example in _EXAMPLES if text in example)
    namespace: t.Dict[str, t.Any] = {'__name__': 'example', **names}
    exec(compile(example, str(_GUIDE), 'exec'), namespace)  # noqa: S102
    return namespace


def _serve_first_feed() -> t.Dict[str, t.Any]:
    def find_cat_posts(cursor: t.Optional[str], limit: int) -> t.Tuple[t.List[str], str]:
        return [_POST][:limit], f'after {cursor}'

    return _run_example('find_cat_posts', find_cat_posts=find_cat_posts)


@pytest.mark.parametrize('example', _EXAMPLES)
def test_names_that_examples_import_exist(example: str) -> None:
    for node in ast.walk(compile(example, str(_GUIDE), 'exec', ast.PyCF_ONLY_AST)):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('atproto'):
            module = importlib.import_module(node.module)
            assert [alias.name for alias in node.names if not hasattr(module, alias.name)] == []


def test_first_feed() -> None:
    server: XrpcServer = _serve_first_feed()['server']
    client = test_client(server)

    page = client.app.bsky.feed.get_feed_skeleton({'feed': f'{_FEEDS}/cats', 'cursor': 'a'})
    assert ([post.post for post in page.feed], page.cursor) == ([_POST], 'after a')
    assert [feed.uri for feed in client.app.bsky.feed.describe_feed_generator().feeds] == [f'{_FEEDS}/cats']
    with pytest.raises(BadRequestError, match='UnknownFeed'):
        client.app.bsky.feed.get_feed_skeleton({'feed': f'{_FEEDS}/dogs'})


def test_cursor() -> None:
    parse_cursor = _run_example('def parse_cursor')['parse_cursor']
    posted_at, cid = parse_cursor('1700000000000::bafy')

    assert (posted_at.isoformat(), cid) == ('2023-11-14T22:13:20+00:00', 'bafy')
    for cursor in ('', 'a::b', '1', '9' * 30 + '::a'):
        with pytest.raises(InvalidRequestError):
            parse_cursor(cursor)


def test_viewer_and_interactions(capsys: pytest.CaptureFixture[str]) -> None:
    names = {'models': models, 'Context': _serve_first_feed()['Context']}
    guide = _run_example('FeedAuth(DID)', **names)
    feeds: FeedGenerator[t.Any] = guide['feeds']
    _run_example('def save_interactions', feeds=feeds, ServiceCredentials=guide['ServiceCredentials'], **names)
    viewers: t.List[t.Optional[str]] = []

    @feeds.feed(f'{_FEEDS}/viewers')
    def save_viewer(params: object, ctx: t.Any) -> models.AppBskyFeedGetFeedSkeleton.Response:
        viewers.append(ctx.auth.did if ctx.auth else None)
        return models.AppBskyFeedGetFeedSkeleton.Response(feed=[])

    server = XrpcServer()
    server.include(feeds)
    alice = Identities().create('alice.test')
    interaction = models.AppBskyFeedDefs.Interaction(item=_POST, event='app.bsky.feed.defs#requestMore')
    for client in (test_client(server, as_=alice), test_client(server)):
        client.app.bsky.feed.get_feed_skeleton({'feed': f'{_FEEDS}/viewers'})
        client.app.bsky.feed.send_interactions(models.AppBskyFeedSendInteractions.Data(interactions=[interaction]))

    assert viewers == [alice.did, None]
    assert capsys.readouterr().out == f'app.bsky.feed.defs#requestMore {_POST}\n' * 2
    with pytest.raises(UnauthorizedError):
        wrong = alice.create_service_token('did:web:other.example.com', 'app.bsky.feed.getFeedSkeleton')
        headers = {'Authorization': f'Bearer {wrong}'}
        test_client(server, headers=headers).app.bsky.feed.get_feed_skeleton({'feed': f'{_FEEDS}/viewers'})


def test_document_of_several_services() -> None:
    server = XrpcServer()
    guide = _run_example('document = DidWebDocument(', server=server, FeedGenerator=FeedGenerator)
    services = guide['document'].to_dict()['service']

    assert [service['id'] for service in services] == ['#bsky_fg', '#my_app']
    assert '/.well-known/did.json' in server.http_routes
    assert not guide['feeds'].http_routes


def test_publishing(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    pds = MemoryPds()
    handle, password = 'my-handle.bsky.social', 'my-app-password'
    account = pds.create_account(handle, password=password)
    monkeypatch.setattr(atproto, 'Client', pds.client)

    _run_example('.login(')

    uri = f'at://{account.did}/app.bsky.feed.generator/cats'
    assert capsys.readouterr().out == f'Feed URI: {uri}\n'
