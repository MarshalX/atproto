import asyncio
import time
import typing as t
from datetime import datetime, timezone
from string import ascii_lowercase
from urllib.parse import parse_qs, urlsplit

import pytest
from atproto_client import models
from atproto_client.models.utils import get_or_create
from atproto_core.cid import CID
from atproto_indexer import AccountEvent, HandlerError, IdentityEvent, JetstreamSource
from atproto_indexer import jetstream as source_module
from atproto_jetstream import client
from atproto_jetstream.exceptions import JetstreamError
from atproto_repo.sync import MemorySyncState

from tests.test_atproto_jetstream.conftest import error_frame, info_frame, message_frame

from .conftest import MakeRunner, MakeServer
from .harness import Runner, WebSocketServer

Post = models.AppBskyFeedPost
_NSID = 'network.bsky.jetstream.subscribeEvents'
_TIME = '2026-08-17T12:00:00.000000Z'
_MICROSECONDS = 1_786_968_000_000_000


@pytest.fixture(autouse=True)
def _no_compression(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client, 'is_available', lambda: False)


def commit_payload(seq: int, **changes: t.Any) -> t.Dict[str, t.Any]:
    return {
        '$type': f'{_NSID}#commit',
        'seq': seq,
        'did': 'did:plc:test',
        'time': _TIME,
        'rev': f'3l3qo2vutsw2{ascii_lowercase[seq % 26]}',
        'operation': 'create',
        'collection': 'app.bsky.feed.post',
        'rkey': 'a',
        **changes,
    }


def post_frame(seq: int, text: str) -> str:
    record = {'$type': 'app.bsky.feed.post', 'text': text, 'createdAt': _TIME}
    return message_frame(commit_payload(seq, record=record))


def event_frame(seq: int, kind: str, **fields: t.Any) -> str:
    upstream = {'did': 'did:plc:test', 'seq': 1, 'time': _TIME, **fields}
    return message_frame({'$type': f'{_NSID}#{kind}', 'seq': seq, 'did': 'did:plc:test', 'time': _TIME, kind: upstream})


def query(server: WebSocketServer, number: int = 0) -> t.Dict[str, t.List[str]]:
    return parse_qs(urlsplit(server.paths[number]).query)


def collect(runner: Runner) -> t.List[t.Any]:
    seen: t.List[t.Any] = []
    runner.on(Post, seen.append)
    runner.on_delete(Post, seen.append)
    runner.indexer.on_identity(runner.adapt(seen.append))
    runner.indexer.on_account(runner.adapt(seen.append))
    runner.indexer.on_invalid(runner.adapt(seen.append))
    return seen


def test_events_are_handled_and_the_cursor_is_stored(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server(
        [
            info_frame(),
            post_frame(5, 'hi'),
            message_frame(commit_payload(6, operation='delete')),
            event_frame(7, 'identity', handle='alice.test'),
            event_frame(8, 'account', active=False, status='deleted'),
            message_frame(commit_payload(9, operation='purge')),
            message_frame(commit_payload(10, cid='nonsense', record={'$type': 'app.bsky.feed.post'})),
            post_frame(11, 'end'),
        ],
        [],
    )
    state = MemorySyncState()
    runner = make_runner(JetstreamSource(state, base_uri=server.url, dids=['did:plc:test']))
    seen = collect(runner)
    runner.run_until(lambda: len(seen) == 5)

    created, deleted, identity, account, last = seen
    assert isinstance(created.record, Post.Record)
    assert created.record.text == 'hi'
    assert deleted.rkey == 'a'
    assert identity == IdentityEvent('did:plc:test', 'alice.test')
    assert account == AccountEvent('did:plc:test', active=False, status='deleted')
    assert last.record.text == 'end'
    assert query(server) == {'collections': ['app.bsky.feed.post'], 'dids': ['did:plc:test']}
    assert state.get_cursor(f'jetstream:{server.url}') == _MICROSECONDS

    make_runner(JetstreamSource(state, base_uri=server.url)).run_until(lambda: len(server.paths) == 2)
    assert query(server, 1)['cursor'] == [str(_MICROSECONDS - 10_000_000)]


def test_records_are_validated_as_they_were_sent(make_runner: MakeRunner, make_server: MakeServer) -> None:
    valid: t.Dict[str, t.Any] = {'$type': 'app.bsky.feed.post', 'text': 'x', 'createdAt': '2026-08-17T12:00:00.000Z'}
    records: t.List[t.Dict[str, t.Any]] = [
        {**valid, 'langs': None},
        {**valid, 'extra': None, 'other': {'a': None}},
        {**valid, 'createdAt': 'nope'},
        {key: value for key, value in valid.items() if key != '$type'},
    ]
    server = make_server(
        [message_frame(commit_payload(seq, record=record)) for seq, record in enumerate(records, start=1)]
    )
    runner = make_runner(JetstreamSource(base_uri=server.url))
    seen = collect(runner)
    runner.run_until(lambda: len(seen) == 4)

    invalid = [event for event in seen if not isinstance(event.record, Post.Record)]
    assert [event.record for event in invalid] == [records[0], records[2], records[3]]
    assert seen[1].record.model_dump(by_alias=True, exclude_unset=True) == records[1]


def test_without_record_handlers_no_records_are_requested(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([])
    runner = make_runner(JetstreamSource(base_uri=server.url))
    runner.run_until(lambda: server.paths)

    assert query(server) == {'kinds': ['identity', 'account']}


def test_a_refusal_of_the_server_is_fatal(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([error_frame('InvalidRequest', 'no')])
    with pytest.raises(JetstreamError, match='InvalidRequest'):
        make_runner(JetstreamSource(base_uri=server.url)).run_until(lambda: False)


def test_old_events_come_from_the_archive_with_a_key(
    make_runner: MakeRunner, make_server: MakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    record = {'$type': 'app.bsky.feed.post', 'text': 'old', 'createdAt': '2026-08-17T12:00:00.000Z'}
    requests: t.List[int] = []

    def get_archived(after_seq: int) -> t.List[t.Any]:
        requests.append(after_seq)
        types = models.NetworkBskyJetstreamSubscribeEvents
        return [get_or_create(commit_payload(seq, record=record), types.Commit) for seq in (4, 5)]

    def replay(client: t.Any, after_seq: int) -> t.Iterator[t.Any]:
        yield from get_archived(after_seq)
        while not client._stopped:
            time.sleep(0.01)

    async def replay_async(client: t.Any, after_seq: int) -> t.AsyncIterator[t.Any]:
        for message in get_archived(after_seq):
            yield message

        await asyncio.Event().wait()

    monkeypatch.setattr(source_module._ArchiveClient, 'replay', replay)
    monkeypatch.setattr(source_module._AsyncArchiveClient, 'replay', replay_async)
    server = make_server([])
    state = MemorySyncState()
    runner = make_runner(JetstreamSource(state, base_uri=server.url, start=3, api_key='key'))
    seen = collect(runner)
    runner.run_until(lambda: len(seen) == 2)

    assert requests == [3]
    assert [event.record.text for event in seen] == ['old', 'old']
    assert state.get_cursor(f'archive:{server.url}') == 5
    assert server.paths == []


def test_a_stop_ends_the_reading_of_the_archive(make_server: MakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
    read: t.List[int] = []
    commit_type = models.NetworkBskyJetstreamSubscribeEvents.Commit

    def replay(_: t.Any, after_seq: int) -> t.Iterator[t.Any]:
        for seq in range(after_seq + 1, after_seq + 100):
            read.append(seq)
            yield get_or_create(commit_payload(seq, operation='delete'), commit_type)

    monkeypatch.setattr(source_module._ArchiveClient, 'replay', replay)
    connection = JetstreamSource(base_uri=make_server().url, start=3, api_key='key').connect(())
    connection.receive(connection.load_cursor(), lambda _: connection.stop())

    assert read == [4, 5]


def test_wrong_accounts_are_refused() -> None:
    with pytest.raises(TypeError, match='collection'):
        JetstreamSource(dids='did:plc:test')
    with pytest.raises(ValueError, match='all accounts'):
        JetstreamSource(dids=[])


def test_another_instance_with_other_numbers_is_continued_at_the_same_time(
    make_runner: MakeRunner, make_server: MakeServer
) -> None:
    def post(seq: int, second: int) -> str:
        record = {'$type': 'app.bsky.feed.post', 'text': str(seq), 'createdAt': _TIME}
        return message_frame(commit_payload(seq, record=record, witnessedAt=f'2026-08-17T12:00:{second}.000000Z'))

    server = make_server([post(1000, 20)], [post(5, 21)], closes=True)
    seen: t.List[t.Any] = []
    runner = make_runner(JetstreamSource(base_uri=server.url))
    runner.on(Post, seen.append)
    runner.run_until(lambda: len(seen) == 2)

    assert [event.record.text for event in seen] == ['1000', '5']
    assert query(server, 1)['cursor'] == [str(_MICROSECONDS + 10_000_000)]


def test_start_is_a_time(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([], [])
    for start in (datetime(2026, 8, 17, 12, tzinfo=timezone.utc), datetime.fromtimestamp(0, timezone.utc)):
        connections = len(server.paths)
        source = JetstreamSource(base_uri=server.url, start=start)
        make_runner(source).run_until(lambda connections=connections: len(server.paths) > connections)

    assert query(server, 0)['cursor'] == [str(_MICROSECONDS - 10_000_000)]
    assert query(server, 1)['cursor'] == [str(10**15)]


@pytest.mark.parametrize(
    'options',
    [{'start': 5}, {'start': datetime(2026, 8, 17)}, {'start': datetime.now(timezone.utc), 'api_key': 'key'}],  # noqa: DTZ001
    ids=['number without archive', 'no time zone', 'time with archive'],
)
def test_wrong_starts_are_refused(options: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValueError, match='start must'):
        JetstreamSource(**options)


def test_links_and_bytes_are_those_of_dag_cbor(make_runner: MakeRunner, make_server: MakeServer) -> None:
    cid = 'bafkreibjfgx2gprinfvicegelk5kosd6y2frmqpqzwqkg7usac74l3t2v4'
    image = {'$type': 'blob', 'ref': {'$link': cid}, 'mimeType': 'image/png', 'size': 1}
    note = {'$type': 'com.example.note', 'data': {'$bytes': 'AAE'}, 'link': {'$link': cid}}
    text = {'$type': 'app.bsky.feed.post', 'text': '', 'createdAt': _TIME}
    embed = {'$type': 'app.bsky.embed.images', 'images': [{'alt': '', 'image': image}]}
    server = make_server(
        [
            message_frame(commit_payload(1, collection='com.example.note', record=note)),
            message_frame(commit_payload(2, record={**text, 'embed': embed})),
            message_frame(commit_payload(3)),
        ]
    )
    runner = make_runner(JetstreamSource(base_uri=server.url))
    seen = collect(runner)
    runner.on('com.example.note', seen.append)
    runner.run_until(lambda: len(seen) == 3)

    records = [event.record for event in seen]
    assert records[0] == {'$type': 'com.example.note', 'data': b'\x00\x01', 'link': CID(cid)}
    assert str(records[1].embed.images[0].image.cid) == cid
    assert records[2] is None


def timed_frame(second: int, witnessed_at: t.Optional[str] = None, **changes: t.Any) -> str:
    time = witnessed_at or f'2026-08-17T12:00:{second:02}.000000Z'
    return message_frame(commit_payload(1, witnessedAt=time, **changes))


def deletion(second: int, rkey: str = 'a', **changes: t.Any) -> str:
    return timed_frame(second, operation='delete', rkey=rkey, **changes)


def creation(second: int, rkey: str = 'a') -> str:
    record = {'$type': 'app.bsky.feed.post', 'text': '', 'createdAt': _TIME}
    return timed_frame(second, rkey=rkey, rev='3l3qo2vutsw2a', record=record)


def handle_all(make_runner: MakeRunner, server: WebSocketServer, last: str = 'end') -> t.List[str]:
    runner = make_runner(JetstreamSource(base_uri=server.url))
    seen: t.List[str] = []
    runner.on(Post, lambda event: seen.append(f'create {event.rkey}'))
    runner.on_delete(Post, lambda event: seen.append(f'delete {event.rkey}'))
    runner.run_until(lambda: f'delete {last}' in seen)
    return seen


def test_a_quiet_account_is_handled_once(make_runner: MakeRunner, make_server: MakeServer) -> None:
    script = [creation(20), deletion(21)]
    server = make_server(script, script, script, [*script, deletion(22, 'end')], closes=True)

    assert handle_all(make_runner, server) == ['create a', 'delete a', 'delete end']


def test_new_events_after_each_replay_are_handled_once(make_runner: MakeRunner, make_server: MakeServer) -> None:
    script = [deletion(20 + number, rkey) for number, rkey in enumerate(['a', 'b', 'c', 'd', 'end'])]
    server = make_server(script[:3], script[:4], script, closes=True)

    assert handle_all(make_runner, server) == [f'delete {rkey}' for rkey in ('a', 'b', 'c', 'd', 'end')]


def test_a_replay_from_before_the_start_is_handled_in_full(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([deletion(31)], [creation(26), deletion(31), deletion(40, 'end')], closes=True)

    assert handle_all(make_runner, server) == ['delete a', 'create a', 'delete a', 'delete end']


def test_a_replay_that_was_cut_off_is_finished_by_the_next(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([deletion(31)], [creation(26)], [creation(26), deletion(31), deletion(40, 'end')], closes=True)

    assert handle_all(make_runner, server) == ['delete a', 'create a', 'delete a', 'delete end']


_ACCOUNT = {'active': False, 'status': 'suspended'}


@pytest.mark.parametrize(
    ('known', 'new'),
    [
        (deletion(20), deletion(20, did='did:plc:other')),
        (deletion(20), deletion(20, rev='3l3qo2vutsw2c')),
        (deletion(20), deletion(20, collection='app.bsky.feed.like')),
        (deletion(20), deletion(20, 'b')),
        (deletion(20), timed_frame(20, operation='update')),
        (event_frame(1, 'identity', handle='a.test'), event_frame(1, 'identity', handle='b.test')),
        (event_frame(1, 'identity'), event_frame(1, 'identity', time='2026-08-17T12:00:01.000000Z')),
        (event_frame(1, 'account', **_ACCOUNT), event_frame(1, 'account', active=True, status='suspended')),
        (event_frame(1, 'account', **_ACCOUNT), event_frame(1, 'account', active=False, status='deleted')),
        (
            event_frame(1, 'account', **_ACCOUNT),
            event_frame(1, 'account', **_ACCOUNT, time='2026-08-17T12:00:01.000000Z'),
        ),
    ],
    ids=[
        'did',
        'rev',
        'collection',
        'rkey',
        'operation',
        'handle',
        'identity_time',
        'active',
        'status',
        'account_time',
    ],
)
def test_similar_events_are_not_taken_for_repeated_ones(
    make_runner: MakeRunner, make_server: MakeServer, known: str, new: str
) -> None:
    server = make_server([known], [known, new], closes=True)
    runner = make_runner(JetstreamSource(base_uri=server.url))
    seen = collect(runner)
    runner.on_delete(models.AppBskyFeedLike, seen.append)
    runner.run_until(lambda: len(seen) >= 2)

    assert len(seen) == 2


def test_memory_of_known_events_is_limited(
    make_runner: MakeRunner, make_server: MakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(source_module, '_MAX_KNOWN', 2)
    script = [deletion(20, rkey) for rkey in 'abc']
    server = make_server(script, [*script, deletion(21, 'end')], closes=True)

    assert handle_all(make_runner, server) == [f'delete {rkey}' for rkey in ('a', 'b', 'c', 'a', 'b', 'c', 'end')]


def test_known_events_after_an_unknown_one_pass(make_runner: MakeRunner, make_server: MakeServer) -> None:
    script = [deletion(20, 'a'), deletion(21, 'b')]
    server = make_server(script, [script[0], deletion(20, 'new'), *script, deletion(22, 'end')], closes=True)

    assert handle_all(make_runner, server) == [f'delete {rkey}' for rkey in ('a', 'b', 'new', 'a', 'b', 'end')]


def test_large_records_fill_the_queue(
    make_runner: MakeRunner, make_server: MakeServer, delivered: t.List[t.Any]
) -> None:
    record = {'$type': 'app.bsky.feed.post', 'text': 'a' * 5000, 'createdAt': _TIME}
    server = make_server([message_frame(commit_payload(1, record=record)), deletion(20, 'end')])
    handle_all(make_runner, server)

    assert 5000 < delivered[0].size < 6000


def test_a_failed_start_leaves_the_cursor(make_runner: MakeRunner, make_server: MakeServer) -> None:
    def fail(_: t.Any) -> None:
        raise ValueError

    server = make_server([deletion(20)])
    state = MemorySyncState()
    name = f'jetstream:{server.url}'
    state.set_cursor(name, _MICROSECONDS + 30_000_000)
    runner = make_runner(JetstreamSource(state, base_uri=server.url))
    runner.on_delete(Post, fail)
    with pytest.raises(HandlerError):
        runner.run_until(lambda: False)

    assert state.get_cursor(name) == _MICROSECONDS + 30_000_000


def test_the_first_event_comes_again_if_it_was_not_handled(make_runner: MakeRunner, make_server: MakeServer) -> None:
    def fail(_: t.Any) -> None:
        raise ValueError

    server = make_server([timed_frame(20, operation='delete')], [])
    state = MemorySyncState()
    runner = make_runner(JetstreamSource(state, base_uri=server.url))
    runner.on_delete(Post, fail)
    with pytest.raises(HandlerError):
        runner.run_until(lambda: False)

    make_runner(JetstreamSource(state, base_uri=server.url)).run_until(lambda: len(server.paths) == 2)
    assert int(query(server, 1)['cursor'][0]) <= _MICROSECONDS + 20_000_000


def test_a_time_far_ahead_does_not_stay_in_the_cursor(make_runner: MakeRunner, make_server: MakeServer) -> None:
    ahead = message_frame(commit_payload(2, rkey='b', operation='delete', witnessedAt='2026-08-19T12:00:00.000000Z'))
    server = make_server(
        [timed_frame(20, operation='delete'), ahead, timed_frame(21, operation='delete', rkey='c')], []
    )
    state = MemorySyncState()
    runner = make_runner(JetstreamSource(state, base_uri=server.url))
    seen = collect(runner)
    runner.run_until(lambda: len(seen) == 3)

    assert state.get_cursor(f'jetstream:{server.url}') == _MICROSECONDS + 21_000_000


def test_an_event_with_a_malformed_time_is_passed_over(make_runner: MakeRunner, make_server: MakeServer) -> None:
    script = [
        deletion(20, witnessed_at='2026-08-17T12:00:20.1234567Z'),
        deletion(21, 'b', witnessed_at='2026-08-17T12:00:21'),
        deletion(22, 'c', witnessed_at='nonsense'),
        deletion(23, 'end'),
    ]

    assert handle_all(make_runner, make_server(script)) == ['delete a', 'delete end']
