"""The labeler and the indexer of ``examples/`` work without a network."""

import runpy
import sqlite3
import typing as t
from contextlib import closing
from pathlib import Path

import atproto_indexer
import pytest
from atproto_client import models
from atproto_client.exceptions import UnauthorizedError
from atproto_identity.resolver import IdResolver
from atproto_indexer import Indexer, VerifiedFirehose
from atproto_repo.sync import RepoTracker, SQLiteSyncState
from atproto_testing import Identities, MemoryPds, test_client

if t.TYPE_CHECKING:
    from atproto_server import AsyncXrpcServer

_EXAMPLES = Path(__file__).parents[2] / 'examples'
_POST_CID = 'bafyreidimyfc6njtlzvuesnhzalaj7z6lfz5sysbgb6btlehycuwswp2ha'


@pytest.fixture(autouse=True)
def _directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)


@pytest.mark.asyncio
async def test_labeler() -> None:
    example = runpy.run_path(str(_EXAMPLES / 'labeler' / 'labeler.py'))
    server: AsyncXrpcServer[None] = example['server']
    identities = Identities()
    moderator, stranger = identities.create('mod.test'), identities.create('bob.test')
    example['MODERATORS'].add(moderator.did)

    uri = f'at://{stranger.did}/app.bsky.feed.post/3kaaaaaaaaa22'
    report = models.ComAtprotoModerationCreateReport.Data(
        reason_type='com.atproto.moderation.defs#reasonSpam',
        subject=models.ComAtprotoRepoStrongRef.Main(uri=uri, cid=_POST_CID),
    )
    with pytest.raises(UnauthorizedError):
        await test_client(server, as_=stranger).com.atproto.moderation.create_report(report)
    await test_client(server, as_=moderator).com.atproto.moderation.create_report(report)

    response = await test_client(server).com.atproto.label.query_labels({'uri_patterns': ['*']})
    assert [(label.uri, label.val) for label in response.labels] == [(uri, 'spam')]


def test_indexer(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip('uvicorn', reason='MemoryPds.serve() needs it')
    pds = MemoryPds()
    alice = pds.create_account('alice.test')
    client = pds.client()
    client.login(alice.handle, alice.password)
    kept, deleted = client.send_post('kept'), client.send_post('deleted')
    client.delete_post(deleted.uri)
    client.like(kept.uri, kept.cid)

    with pds.serve() as url:

        def connect_to_pds(state: SQLiteSyncState, dids: t.Set[str]) -> VerifiedFirehose:
            dids.add(alice.did)
            tracker = RepoTracker(state, resolver=IdResolver(plc_url=pds.plc_url), policy='strict', allow_http=True)
            return VerifiedFirehose(tracker=tracker, base_uri=url.replace('http', 'ws') + '/xrpc', dids=dids, start=0)

        monkeypatch.setattr(atproto_indexer, 'VerifiedFirehose', connect_to_pds)
        indexer: Indexer = runpy.run_path(str(_EXAMPLES / 'indexer' / 'indexer.py'))['indexer']

        @indexer.on(models.AppBskyFeedLike)
        def stop(_: object) -> None:
            indexer.stop()

        indexer.run()

    with closing(sqlite3.connect('posts.db')) as db:
        rows: t.List[t.Tuple[str, str]] = db.execute('SELECT uri, text FROM posts').fetchall()
    assert rows == [(kept.uri, 'kept')]
